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

"""The collection: a roms folder with one folder per platform and a database of the scans.

The roms folder is only read. The database is SQLite (part of Python) in the folder Database of
the game repository (see Repository); version 0.24 kept it in the hidden folder .rom_cleanup_workbench
of the roms folder. It keeps the facts of each scan (files, sizes, ZIP contents, checksums), not the
decisions: the rules decide again from these facts in a moment, with the current settings.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import sys
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path, PurePath, PurePosixPath

from rom_cleanup_workbench import (
    Config, FileFacts, GroupResult, ZipMember, _is_hidden, decide, known_checksums, read_facts, rom_files,
    rom_files_with_stat, rom_name, scan_facts, settle_kept_by_hand,
)

# The state of a platform in the overview.
NOT_SCANNED = "not_scanned"
NO_GAMES = "no_games"  # set by hand: the folder holds no games; never scanned, never opened
WHOLE, METADATA = "whole", "metadata"  # the kinds of an included collection (Merkliste 54)
OMITTED = "omitted"  # set by hand (n twice): as no games, and the golden copy leaves it out (Merkliste 64)
NO_GAMES_STATES = (NO_GAMES, OMITTED)
CURRENT = "current"
CHANGED = "changed"

DATABASE_FOLDER = ".rom_cleanup_workbench"
DATABASE_NAME = "rom_cleanup_workbench.sqlite"
SCHEMA_VERSION = 18  # 2: platforms.no_games; 3: game_info, media, gamelist_files; 4: gamelist_files.source;
# 5: platforms.removed; 6: game_info.donor_json; 8: platforms.info_points (7, never released: info_games);
# 9: platforms.system; 10: golden_files, golden_platforms (the golden copy);
# 11: platforms.merge_into, platforms.golden_name (the plan: j, v and F2 no longer change the collection);
# 12: platforms.apart (a folder of a system that stays a platform of its own, taken back with j);
# 13: profiles (what a target's profile takes from the golden copy, workbench_profiles);
# 14: locked_games (games of the golden copy that go to no target);
# 15: sources (other collections included in this one, Merkliste 50), donor_checksums (Merkliste 53)
# 16: sources.kind, sources.stamp (a collection only for information and media, Merkliste 54)
# 17: media.kept_from (a donor's medium copied into the game repository, Merkliste 66)
# 18: stamps (what F12 did last by itself, such as the arcade folders among themselves, Merkliste 69)
_UNREAD = object()  # a stamp not read yet (None means: there is no gamelist.xml)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS schema_info (version INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS stamps (name TEXT PRIMARY KEY, stamp TEXT);  -- see Collection.stamp
CREATE TABLE IF NOT EXISTS platforms (
    id INTEGER PRIMARY KEY,
    folder TEXT NOT NULL UNIQUE,
    last_scan TEXT,
    files INTEGER,
    games INTEGER,
    marked INTEGER,
    problematic INTEGER,  -- unused since 2026-11-29: the overview has no such column any more
    summary_key TEXT,
    config_json TEXT,
    no_games INTEGER NOT NULL DEFAULT 0,
    removed INTEGER,
    info_points INTEGER,  -- the metadata points of all games together, for the overview (see METADATA_WEIGHTS)
    system TEXT,  -- the system assigned by hand (a standard name of workbench_platforms); NULL: recognized
    merge_into TEXT,  -- planned (j, v): the folder this one goes into in the golden copy; NULL: none
    golden_name TEXT,  -- planned (F2): the folder's name in the golden copy; NULL: by its system or its own
    apart INTEGER NOT NULL DEFAULT 0  -- 1: not joined with the other folders of its system (taken back with j)
);
-- What the search over all platforms looks through (workbench_search.pack): a platform's games as the rules left
-- them, written with its summary; it holds only while summary_key is the platform's own.
CREATE TABLE IF NOT EXISTS found_games (
    platform_id INTEGER PRIMARY KEY REFERENCES platforms(id) ON DELETE CASCADE,
    summary_key TEXT NOT NULL,
    games TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS files (
    id INTEGER PRIMARY KEY,
    platform_id INTEGER NOT NULL REFERENCES platforms(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    size INTEGER,
    mtime_ns INTEGER,
    sha256 TEXT,
    zip_error_kind TEXT,
    zip_error_text TEXT NOT NULL DEFAULT '',
    UNIQUE (platform_id, name)
);
CREATE TABLE IF NOT EXISTS zip_members (
    file_id INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    name TEXT NOT NULL,
    size INTEGER NOT NULL,
    sha256 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS confirmed_saves (
    platform_id INTEGER NOT NULL REFERENCES platforms(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    size INTEGER NOT NULL,
    UNIQUE (platform_id, name)
);
CREATE TABLE IF NOT EXISTS manual_moves (
    platform_id INTEGER NOT NULL REFERENCES platforms(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    size INTEGER,
    mtime_ns INTEGER,
    decision TEXT NOT NULL,
    UNIQUE (platform_id, name)
);
CREATE INDEX IF NOT EXISTS zip_members_file ON zip_members (file_id);
-- What the gamelist.xml (and later the workbench) knows about a ROM; rom is relative to the platform folder.
CREATE TABLE IF NOT EXISTS game_info (
    platform_id INTEGER NOT NULL REFERENCES platforms(id) ON DELETE CASCADE,
    rom TEXT NOT NULL,
    kind TEXT NOT NULL DEFAULT 'game',
    name TEXT, sortname TEXT, description TEXT, rating REAL, release_date TEXT,
    developer TEXT, publisher TEXT, genre TEXT, players TEXT, region TEXT, lang TEXT,
    favorite INTEGER, hidden INTEGER, kidgame INTEGER, playcount INTEGER, playtime INTEGER, last_played TEXT,
    xml_id TEXT,
    extra_json TEXT,
    edited_json TEXT,
    created INTEGER NOT NULL DEFAULT 0,
    donor_json TEXT,  -- column -> where it was taken from when enriching from another collection
    UNIQUE (platform_id, rom)
);
-- 1:n: the media of a ROM, one row per category (one file may serve several categories).
CREATE TABLE IF NOT EXISTS media (
    platform_id INTEGER NOT NULL REFERENCES platforms(id) ON DELETE CASCADE,
    rom TEXT,
    category TEXT NOT NULL,
    path TEXT NOT NULL,
    origin TEXT NOT NULL,
    size INTEGER,
    mtime_ns INTEGER,
    kept_from TEXT,  -- a donor's medium kept in the game repository: where it was in the donor
    UNIQUE (platform_id, rom, category, path)
);
CREATE INDEX IF NOT EXISTS media_path ON media (path);  -- keeping a donor's media finds its rows (Merkliste 71)
-- The gamelist.xml read last: to see whether it changed, and what its import reported.
CREATE TABLE IF NOT EXISTS gamelist_files (
    platform_id INTEGER NOT NULL UNIQUE REFERENCES platforms(id) ON DELETE CASCADE,
    size INTEGER,
    mtime_ns INTEGER,
    sha256 TEXT,
    imported_at TEXT,
    provider_json TEXT,
    entries INTEGER,
    problems_json TEXT,
    notes_json TEXT,
    source TEXT
);
-- The golden copy's own files (path relative to the Golden Copy folder, with "/"): only these are ever
-- replaced or deleted there. folder: the platform folder of the collection it came from ("" for none).
CREATE TABLE IF NOT EXISTS golden_files (
    path TEXT PRIMARY KEY,
    folder TEXT NOT NULL,
    source TEXT NOT NULL,  -- the source file relative to the roms folder, or "gamelist" for a written one
    size INTEGER,
    mtime_ns INTEGER
);
CREATE INDEX IF NOT EXISTS golden_files_source ON golden_files (source);  -- the same (Merkliste 71)
-- What the golden copy of a platform was built from (golden_key), to show whether it is up to date.
CREATE TABLE IF NOT EXISTS golden_platforms (
    folder TEXT PRIMARY KEY,
    key TEXT NOT NULL,
    built TEXT NOT NULL
);
-- A profile of a target (workbench_profiles.Profile): its name, target system and what it takes, as JSON.
CREATE TABLE IF NOT EXISTS profiles (
    name TEXT PRIMARY KEY,
    backend TEXT NOT NULL,
    rules_json TEXT NOT NULL
);
-- A game of the golden copy locked by hand (Merkliste 29): its path there ("nes/Contra (USA).nes"). It stays in
-- the golden copy, but no export takes it.
CREATE TABLE IF NOT EXISTS locked_games (
    path TEXT PRIMARY KEY
);
-- Another collection included in this one (Merkliste 50): only read, its folders are platforms of this
-- database with the key "+<name>|<folder>". position: the order of the list (the precedence on a tie).
-- Checksums of a donor's files, read while enriching (Merkliste 53): a donor is never scanned, and its large
-- files (CD images) were read again on every run. folder: the donor folder (normcase'd absolute path); member:
-- '' for a plain file, else the ZIP member (every member is listed, sha256 NULL where none was needed yet).
-- size and mtime_ns are those of the file: another file there makes the rows of the old one worthless.
CREATE TABLE IF NOT EXISTS donor_checksums (
    folder TEXT NOT NULL,
    name TEXT NOT NULL,
    member TEXT NOT NULL,
    member_size INTEGER,
    size INTEGER NOT NULL,
    mtime_ns INTEGER NOT NULL,
    sha256 TEXT,
    PRIMARY KEY (folder, name, member)
);
CREATE TABLE IF NOT EXISTS sources (
    name TEXT PRIMARY KEY,
    path TEXT NOT NULL,
    position INTEGER NOT NULL,
    last_seen TEXT,
    kind TEXT NOT NULL DEFAULT 'whole',
    stamp TEXT
);
"""


@dataclass
class PlatformRow:
    """What the database knows about a platform folder; None everywhere if it was never scanned."""

    folder: str
    last_scan: str | None = None
    files: int | None = None
    games: int | None = None
    marked: int | None = None
    summary_key: str | None = None
    has_own_config: bool = False
    removed: int | None = None
    info_points: int | None = None


def tr_error(key: str, **values) -> str:
    from translations import tr

    return tr(key, **values)


# The game repository ----------------------------------------------------------------------------
#
# The collection (the roms folder, "Originals") is only read. Everything the program writes lives
# in a game repository next to it: Database/ now, the golden copy and the targets later.
# Database/repository.json names the collection: a folder of the repository (relative) or any
# folder elsewhere (absolute). The roms folder stays the "root" the rest of the program works with.

REPOSITORY_DATABASE = "Database"
REPOSITORY_FILE = "repository.json"
ORIGINALS = "Originals"
_repositories: dict[str, Path] = {}  # the collections of the repositories opened so far -> repository


class NoRepository(ValueError):
    """A roms folder without a game repository: the program writes nothing next to it on its own."""


# A game repository stays on the operating system it was created on (Merkliste 98): repository.json and
# the database keep Windows paths (O:\..., \\NAS\...) or Linux paths (/volume1/...), and nothing translates
# them. repository.json notes the system; an older one without the note shows it by its collection's path.
WINDOWS, LINUX = "windows", "linux"
SYSTEM_NAMES = {WINDOWS: "Windows", LINUX: "Linux"}


def this_system() -> str:
    return WINDOWS if os.name == "nt" else LINUX


def _system_of(data: dict) -> str | None:
    """The system a repository.json belongs to; None where it does not tell (a relative collection)."""
    system = data.get("system")
    if system in SYSTEM_NAMES:
        return system
    originals = data.get("originals")
    if not isinstance(originals, str):
        return None
    if re.match(r"[A-Za-z]:[\\/]", originals) or originals.startswith("\\\\"):
        return WINDOWS
    if originals.startswith("/"):
        return LINUX
    return None


def other_system(folder: Path) -> str | None:
    """The system a game repository of another operating system was created on; None for any other folder."""
    try:
        with open(Path(folder) / REPOSITORY_DATABASE / REPOSITORY_FILE, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return None
    system = _system_of(data) if isinstance(data, dict) else None
    return system if system is not None and system != this_system() else None


def other_system_message(folder: Path) -> str | None:
    """The message for a game repository of another operating system: the folder itself or the game
    repository around a roms folder or a platform folder; None if it is none."""
    folder = Path(folder)
    for candidate in (folder, folder.parent, folder.parent.parent):
        system = other_system(candidate)
        if system is not None:
            return tr_error("repository.other_system", folder=candidate, system=SYSTEM_NAMES[system],
                            this=SYSTEM_NAMES[this_system()])
    return None


@dataclass(frozen=True)
class Repository:
    folder: Path
    originals: Path
    name: str = ""  # the name the user gave it; the folder's name where it has none

    def __post_init__(self):
        object.__setattr__(self, "name", self.name or Path(self.folder).name)  # frozen

    @property
    def database(self) -> Path:
        return self.folder / REPOSITORY_DATABASE


def _same_key(path: Path) -> str:
    try:
        path = Path(path).resolve()
    except OSError:
        path = Path(path).absolute()
    return os.path.normcase(str(path))


def _inside(path: Path, folder: Path) -> bool:
    """path is folder or lies below it."""
    path_key, folder_key = _same_key(path), _same_key(folder)
    return path_key == folder_key or path_key.startswith(folder_key.rstrip("\\/") + os.sep)


def read_repository(folder: Path) -> Repository | None:
    """The game repository in this folder, or None; an opened repository makes its collection known."""
    folder = Path(folder)
    try:
        with open(folder / REPOSITORY_DATABASE / REPOSITORY_FILE, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return None
    originals = data.get("originals") if isinstance(data, dict) else None
    if not isinstance(originals, str) or not originals:
        return None
    if _system_of(data) not in (None, this_system()):
        return None  # created on another operating system: other_system_message tells why it does not open
    name = data.get("name") if isinstance(data.get("name"), str) else ""
    repository = Repository(folder, folder / originals, name.strip())  # an absolute path replaces the folder
    _repositories[_same_key(repository.originals)] = folder
    return repository


def in_use_message(folder: Path) -> str | None:
    """Locks the game repository of folder (itself, its roms folder or a platform) for this program; the message
    if another program has it open (Merkliste 313)."""
    import workbench_lock
    from translations import tr

    repository = read_repository(folder) or repository_of(collection_root(folder) or Path(folder))
    if repository is None:
        return None
    other = workbench_lock.take(repository.database)
    if other is None:
        return None
    who = tr("repository.in_use_by", computer=other["computer"], since=str(other.get("since", "?")).replace("T", " ")) \
        if other.get("computer") else ""
    return tr("repository.in_use", folder=repository.folder, who=who)


def is_repository(folder: Path) -> bool:
    return read_repository(folder) is not None


def repository_of(roms: Path) -> Repository | None:
    """The game repository of a roms folder: one opened before, or the folder around it."""
    key = _same_key(roms)
    folder = _repositories.get(key)
    if folder is not None:
        repository = read_repository(folder)
        if repository is not None and _same_key(repository.originals) == key:
            return repository
        _repositories.pop(key, None)
    repository = read_repository(Path(roms).parent)
    return repository if repository is not None and _same_key(repository.originals) == key else None


def old_database(roms: Path) -> Path | None:
    """The database version 0.24 and older kept in the hidden folder of the roms folder."""
    path = Path(roms) / DATABASE_FOLDER / DATABASE_NAME
    return path if path.is_file() else None


def create_repository(folder: Path, originals: Path, name: str | None = None) -> tuple[Repository, bool]:
    """Makes folder the game repository of the roms folder originals; nothing is written into originals.

    A database of version 0.24 in the roms folder is copied (it stays where it is). Returns the
    repository and whether such a database was taken over.
    """
    folder, originals = Path(folder), Path(originals)
    if not originals.is_dir():
        raise ValueError(tr_error("repository.no_originals", originals=originals))
    if _inside(folder, originals):
        raise ValueError(tr_error("repository.inside_originals", folder=folder, originals=originals))
    if other_system(folder) is not None:
        raise ValueError(other_system_message(folder))  # its repository.json stays as it is
    from workbench_devices import not_mounted

    if not_mounted(folder):
        raise ValueError(tr_error("repository.not_mounted", folder=folder))
    existing = read_repository(folder)
    if existing is not None and _same_key(existing.originals) != _same_key(originals):
        raise ValueError(tr_error("repository.other_originals", folder=folder, originals=existing.originals))
    database = folder / REPOSITORY_DATABASE
    database.mkdir(parents=True, exist_ok=True)
    if _inside(originals, folder):
        reference = Path(os.path.relpath(originals, folder)).as_posix()
    else:
        reference = str(originals.absolute())
    with open(database / REPOSITORY_FILE, "w", encoding="utf-8") as handle:
        json.dump({"originals": reference, "name": (name or "").strip() or folder.name, "system": this_system()},
                  handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    taken_over = False
    old = old_database(originals)
    if old is not None and not (database / DATABASE_NAME).exists():
        source = sqlite3.connect(f"{old.resolve().as_uri()}?mode=ro", uri=True)
        target = sqlite3.connect(database / DATABASE_NAME)
        try:
            source.backup(target)  # a consistent copy; the old database is only read
        finally:
            target.close()
            source.close()
        taken_over = True
    repository = read_repository(folder)
    return repository, taken_over


def proposed_name(roms: Path) -> str:
    """The name proposed for a new game repository: the roms folder's, or the folder around it where the
    roms folder has a general name (roms, Originals)."""
    roms = Path(roms)
    if roms.name.casefold() in ("roms", ORIGINALS.casefold()) and roms.parent.name:
        return roms.parent.name
    return roms.name


def proposed_repository(roms: Path) -> Path:
    """Where the question offers to create the game repository of a roms folder: next to it."""
    roms = Path(roms)
    if roms.name.casefold() == ORIGINALS.casefold():
        return roms.parent  # Game-Repository/Originals: the folder around it
    for name in ("Game-Repository", f"Game-Repository {roms.name}"):
        candidate = roms.parent / name
        repository = read_repository(candidate)
        if not candidate.exists() or (repository is not None
                                      and _same_key(repository.originals) == _same_key(roms)):
            return candidate
    return roms.parent / f"Game-Repository {roms.name}"


def forget_repositories() -> None:
    """Forgets the repositories opened so far (for the tests)."""
    _repositories.clear()


BEFORE = "_before"  # in donor_json: column -> our own value a donor's longer text replaced (Merkliste 21)


class Collection:
    """A roms folder and its database in its game repository; opening creates the database if it is missing.

    The roms folder itself is only read: a roms folder without a game repository is refused.
    """

    def __init__(self, root: Path):
        self.root = Path(root)
        repository = repository_of(self.root)
        if repository is None:
            raise NoRepository(tr_error("repository.missing", roms=self.root))
        self.repository = repository
        folder = repository.database
        folder.mkdir(exist_ok=True)
        self.path = folder / DATABASE_NAME
        self._db = sqlite3.connect(self.path)
        self.waiting = None  # the platforms a donor waits for (_waits_for_donor)
        self._db.execute("PRAGMA foreign_keys = ON")
        with self._db:
            self._db.executescript(_SCHEMA)
            if self._db.execute("SELECT COUNT(*) FROM schema_info").fetchone()[0] == 0:
                self._db.execute("INSERT INTO schema_info (version) VALUES (?)", (SCHEMA_VERSION,))
        version = self._db.execute("SELECT version FROM schema_info").fetchone()[0]
        if version > SCHEMA_VERSION:
            self.close()
            raise ValueError(f"database version {version} is newer than this program ({SCHEMA_VERSION})")
        if version < 2:  # an older database gets the new column; nothing else changes
            with self._db:
                self._db.execute("ALTER TABLE platforms ADD COLUMN no_games INTEGER NOT NULL DEFAULT 0")
                self._db.execute("UPDATE schema_info SET version = 2")
        if version < 3:  # the new tables were created above
            with self._db:
                self._db.execute("UPDATE schema_info SET version = 3")
        if version < 4:  # where the gamelist.xml was read; a table created above has it already
            columns = {row[1] for row in self._db.execute("PRAGMA table_info(gamelist_files)")}
            with self._db:
                if "source" not in columns:
                    self._db.execute("ALTER TABLE gamelist_files ADD COLUMN source TEXT")
                self._db.execute("UPDATE schema_info SET version = 4")
        if version < 5:  # games of which nothing remains, for the overview; counted again at once
            columns = {row[1] for row in self._db.execute("PRAGMA table_info(platforms)")}
            with self._db:
                if "removed" not in columns:
                    self._db.execute("ALTER TABLE platforms ADD COLUMN removed INTEGER")
                self._db.execute("UPDATE platforms SET summary_key = NULL")
                self._db.execute("UPDATE schema_info SET version = 5")
        if version < 6:  # fields taken from another collection; a table created above has it already
            columns = {row[1] for row in self._db.execute("PRAGMA table_info(game_info)")}
            with self._db:
                if "donor_json" not in columns:
                    self._db.execute("ALTER TABLE game_info ADD COLUMN donor_json TEXT")
                self._db.execute("UPDATE schema_info SET version = 6")
        if version < 8:  # how complete the metadata are, for the overview; counted again at once
            columns = {row[1] for row in self._db.execute("PRAGMA table_info(platforms)")}
            with self._db:
                if "info_points" not in columns:
                    self._db.execute("ALTER TABLE platforms ADD COLUMN info_points INTEGER")
                self._db.execute("UPDATE platforms SET summary_key = NULL")
                self._db.execute("UPDATE schema_info SET version = 8")
        if version < 9:  # the system assigned by hand; a table created above has it already
            columns = {row[1] for row in self._db.execute("PRAGMA table_info(platforms)")}
            with self._db:
                if "system" not in columns:
                    self._db.execute("ALTER TABLE platforms ADD COLUMN system TEXT")
                self._db.execute("UPDATE schema_info SET version = 9")
        if version < 10:  # the tables of the golden copy were created above
            with self._db:
                self._db.execute("UPDATE schema_info SET version = 10")
        if version < 11:  # the plan of merges and names; a table created above has the columns already
            columns = {row[1] for row in self._db.execute("PRAGMA table_info(platforms)")}
            with self._db:
                for column in ("merge_into", "golden_name"):
                    if column not in columns:
                        self._db.execute(f"ALTER TABLE platforms ADD COLUMN {column} TEXT")
                self._db.execute("UPDATE schema_info SET version = 11")
        if version < 12:  # folders kept apart from their system's; a table created above has the column already
            columns = {row[1] for row in self._db.execute("PRAGMA table_info(platforms)")}
            with self._db:
                if "apart" not in columns:
                    self._db.execute("ALTER TABLE platforms ADD COLUMN apart INTEGER NOT NULL DEFAULT 0")
                self._db.execute("UPDATE schema_info SET version = 12")
        if version < 13:  # the profiles of the targets: the table was created above
            with self._db:
                self._db.execute("UPDATE schema_info SET version = 13")
        if version < 14:  # the locked games: the table was created above
            with self._db:
                self._db.execute("UPDATE schema_info SET version = 14")
        if version < 15:  # the included collections: the table was created above
            with self._db:
                self._db.execute("UPDATE schema_info SET version = 15")
        if version < 16:  # the kind of an included collection; a table created above has the columns already
            columns = {row[1] for row in self._db.execute("PRAGMA table_info(sources)")}
            with self._db:
                if "kind" not in columns:
                    self._db.execute("ALTER TABLE sources ADD COLUMN kind TEXT NOT NULL DEFAULT 'whole'")
                if "stamp" not in columns:
                    self._db.execute("ALTER TABLE sources ADD COLUMN stamp TEXT")
                self._db.execute("UPDATE schema_info SET version = 16")
        if version < 17:  # where a kept donor medium came from; a table created above has the column already
            columns = {row[1] for row in self._db.execute("PRAGMA table_info(media)")}
            with self._db:
                if "kept_from" not in columns:
                    self._db.execute("ALTER TABLE media ADD COLUMN kept_from TEXT")
                self._db.execute("UPDATE schema_info SET version = 17")
        if version < 18:  # the table was created above
            with self._db:
                self._db.execute("UPDATE schema_info SET version = 18")
        if self.stamp("cleaned") is None:
            self._clean()
        if self.stamp("years") is None:
            self._take_years()
        if self.stamp("ratings") is None:
            self._scale_ratings()
        _register_sources(self.root, self.sources())

    def _clean(self) -> None:
        """Once per database: impossible release dates become unknown, so that they can be filled (Merkliste 242),
        text files among the games are no games (240), and the overview counts anew. Fields changed by hand stay."""
        from workbench_gamelist import plausible_date

        dates = [(row_id,) for row_id, day, edited in self._db.execute(
            "SELECT rowid, release_date, edited_json FROM game_info WHERE release_date IS NOT NULL")
            if day and plausible_date(day) is None and "release_date" not in json.loads(edited or "[]")]
        texts = [(row_id,) for row_id, rom in self._db.execute("SELECT rowid, rom FROM game_info WHERE kind = 'game'")
                 if is_document(rom)]
        with self._db:
            self._db.executemany("UPDATE game_info SET release_date = NULL WHERE rowid = ?", dates)
            self._db.executemany("UPDATE game_info SET kind = 'no_game' WHERE rowid = ?", texts)
            self._db.execute("UPDATE platforms SET summary_key = NULL")
            self._db.execute("INSERT OR REPLACE INTO stamps (name, stamp) VALUES ('cleaned', '1')")

    def _take_years(self) -> None:
        """Once per database: a release date that is only a year ("1998") was kept as an unknown field; now it is
        the game's (Merkliste 251). Only these platforms count anew. A full date from elsewhere stays."""
        from workbench_gamelist import is_year, plausible_date

        rows, platforms = [], set()
        for row_id, platform_id, day, extra_json, edited, donor_json in self._db.execute(
                "SELECT rowid, platform_id, release_date, extra_json, edited_json, donor_json FROM game_info "
                "WHERE extra_json LIKE '%\"releasedate\"%'"):
            extra = json.loads(extra_json)
            year = next((text for tag, text, _attributes in extra if tag == "releasedate" and is_year(text)), None)
            if year is None:
                continue
            donor = json.loads(donor_json or "{}")
            if not day and "release_date" not in json.loads(edited or "[]"):
                day = plausible_date(year)
            elif "release_date" in donor and plausible_date(year):
                donor.setdefault(BEFORE, {}).setdefault("release_date", year)  # the collection's own
            extra = [item for item in extra if not (item[0] == "releasedate" and is_year(item[1]))]
            rows.append((day, json.dumps(extra, ensure_ascii=False) if extra else None,
                         json.dumps(donor, ensure_ascii=False) if donor else None, row_id))
            platforms.add((platform_id,))
        with self._db:
            self._db.executemany("UPDATE game_info SET release_date = ?, extra_json = ?, donor_json = ? "
                                 "WHERE rowid = ?", rows)
            self._db.executemany("UPDATE platforms SET summary_key = NULL WHERE id = ?", sorted(platforms))
            self._db.execute("INSERT OR REPLACE INTO stamps (name, stamp) VALUES ('years', '1')")

    def _scale_ratings(self) -> None:
        """Once per database: ratings from 0 to 10 become 0 to 1 (Merkliste 281), and 1969-12-31 becomes unknown, so
        that it can be filled (282). Only these platforms count anew; what was changed by hand stays."""
        from workbench_gamelist import common_scale, plausible_date

        lists, changes, platforms = {}, [], set()
        for row_id, platform_id, rating, day, edited, donor in self._db.execute(
                "SELECT rowid, platform_id, rating, release_date, edited_json, donor_json FROM game_info "
                "WHERE rating IS NOT NULL OR release_date = '1969-12-31'"):
            by_hand = json.loads(edited or "[]")
            if day and plausible_date(day) is None and "release_date" not in by_hand:
                changes.append(("release_date", None, row_id))
                platforms.add((platform_id,))
            if rating is not None and "rating" not in by_hand and "rating" not in json.loads(donor or "{}"):
                lists.setdefault(platform_id, []).append((row_id, rating))
        for platform_id, rows in lists.items():  # a platform's ratings come from its one gamelist.xml
            for (row_id, rating), scaled in zip(rows, common_scale([rating for _row, rating in rows])):
                if scaled != rating:
                    changes.append(("rating", scaled, row_id))
                    platforms.add((platform_id,))
        with self._db:
            for column, value, row_id in changes:
                self._db.execute(f"UPDATE game_info SET {column} = ? WHERE rowid = ?", (value, row_id))
            self._db.executemany("UPDATE platforms SET summary_key = NULL WHERE id = ?", sorted(platforms))
            self._db.execute("INSERT OR REPLACE INTO stamps (name, stamp) VALUES ('ratings', '1')")

    def close(self) -> None:
        self._db.close()

    def key(self, directory: Path) -> str:
        """A folder's name in the database: relative to the roms folder, "nes" or, for a collection subfolder,
        "famicom/# PT-BR #"."""
        return folder_key(self.root, directory)

    def __enter__(self) -> "Collection":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    # Included collections (Merkliste 50) ------------------------------------------------------

    def sources(self) -> list[tuple[str, Path]]:
        """The collections included in this one with their games, in the order of their precedence:
        (name, folder)."""
        return [(name, Path(path)) for name, path in
                self._db.execute("SELECT name, path FROM sources WHERE kind = ? ORDER BY position, name", (WHOLE,))]

    def donors(self) -> list[tuple[str, Path]]:
        """The collections included only for their information and media (Merkliste 54): (name, folder)."""
        return [(name, Path(path)) for name, path in
                self._db.execute("SELECT name, path FROM sources WHERE kind = ? ORDER BY position, name",
                                 (METADATA,))]

    def donor_stamp(self, name: str) -> str | None:
        """What the donor and the own collection looked like when it last gave its information."""
        row = self._db.execute("SELECT stamp FROM sources WHERE name = ?", (name,)).fetchone()
        return row[0] if row else None

    def set_donor_stamp(self, name: str, stamp: str | None) -> None:
        with self._db:
            self._db.execute("UPDATE sources SET stamp = ? WHERE name = ?", (stamp, name))

    def stamp(self, name: str) -> str | None:
        """What a step F12 does by itself saw last time (arcade folders among themselves: "within")."""
        row = self._db.execute("SELECT stamp FROM stamps WHERE name = ?", (name,)).fetchone()
        return row[0] if row else None

    def set_stamp(self, name: str, stamp: str) -> None:
        with self._db:
            self._db.execute("INSERT OR REPLACE INTO stamps (name, stamp) VALUES (?, ?)", (name, stamp))

    def is_distributed(self, folder: str) -> bool:
        """A mixed folder spread over the platforms (Merkliste 68); the stamp keeps its state from before + 1."""
        return self.stamp("distributed|" + folder) is not None

    def set_distributed(self, folder: str, distributed: bool) -> None:
        with self._db:
            if distributed:
                self._db.execute("INSERT OR REPLACE INTO stamps (name, stamp) VALUES (?, '1')",
                                 ("distributed|" + folder,))
            else:
                self._db.execute("DELETE FROM stamps WHERE name = ?", ("distributed|" + folder,))

    def unassignable(self) -> list[str]:
        """The subfolders found unassignable (Merkliste 91): their files belong in the list of what is not spread."""
        return sorted(name.split("|", 1)[1] for (name,) in self._db.execute(
            "SELECT name FROM stamps WHERE name LIKE 'unassignable|%'"))

    def distributed(self) -> list[str]:
        return sorted(name.split("|", 1)[1] for (name,) in self._db.execute(
            "SELECT name FROM stamps WHERE name LIKE 'distributed|%'"))

    def info_stamp(self, folders) -> str:
        """The game information of these folders in short: entries, filled text and media."""
        parts = []
        for folder in sorted(folders):
            platform_id = self._platform_id(folder, create=False)
            if platform_id is None:
                continue
            info = self._db.execute(
                "SELECT COUNT(*), COALESCE(SUM(LENGTH(COALESCE(description, '')) + LENGTH(COALESCE(developer, '')) "
                "+ LENGTH(COALESCE(genre, ''))), 0) FROM game_info WHERE platform_id = ?", (platform_id,)).fetchone()
            media = self._db.execute("SELECT COUNT(*) FROM media WHERE platform_id = ?", (platform_id,)).fetchone()[0]
            parts.append(f"{folder}={info[0]}:{info[1]}:{media}")
        return ";".join(parts)

    def files_stamp(self) -> str:
        """The own collection's files in short: their number and size; new or gone games change it."""
        count, size = self._db.execute("SELECT COUNT(*), COALESCE(SUM(size), 0) FROM files").fetchone()
        return f"{count}:{size}"

    def add_source(self, name: str, path: Path, kind: str = "whole") -> None:
        """Includes another roms folder under a short name; it is only read. kind: "whole" (its games too)
        or "metadata" (only its information and media, Merkliste 54). Raises ValueError with a text for the
        user where the name or the folder cannot be taken."""
        name = (name or "").strip()
        path = Path(path)
        if not name or any(sign in name for sign in SOURCE_SIGNS):
            raise ValueError(tr_error("sources.bad_name", name=name))
        everything = self.sources() + self.donors()
        taken = {other.casefold() for other, _path in everything}
        if name.casefold() in taken:
            raise ValueError(tr_error("sources.name_taken", name=name))
        if not path.is_dir():
            raise ValueError(tr_error("sources.missing", folder=path))
        golden = self.repository.folder
        for other in [self.root, golden, *(folder for _name, folder in everything)]:
            if _inside(path, other) or _inside(other, path):
                raise ValueError(tr_error("sources.overlaps", folder=path, other=other))
        with self._db:
            position = self._db.execute("SELECT COALESCE(MAX(position), 0) + 1 FROM sources").fetchone()[0]
            self._db.execute("INSERT INTO sources (name, path, position, kind) VALUES (?, ?, ?, ?)",
                             (name, str(path), position, METADATA if kind == METADATA else WHOLE))
        _register_sources(self.root, self.sources())

    def remove_source(self, name: str, keep: bool = False) -> int:
        """Takes an included collection out again: its platforms leave the database (the next F12 takes their
        games out of the golden copy). One only for information and media gives back what it filled, unless
        keep: then it only leaves the list (Merkliste 69). The folder itself is not touched. Returns the
        platforms dropped."""
        donor = dict(self.donors()).get(name)
        if donor is not None and not keep:
            self.discard_enrichment(donor.name, str(donor.absolute()))
        prefix = source_prefix(name)
        keys = [key for (key,) in self._db.execute("SELECT folder FROM platforms") if key.startswith(prefix)]
        with self._db:
            self._db.execute("DELETE FROM sources WHERE name = ?", (name,))
            self._db.executemany("DELETE FROM platforms WHERE folder = ?", [(key,) for key in keys])
            self._db.executemany("UPDATE platforms SET merge_into = NULL, summary_key = NULL WHERE merge_into = ?",
                                 [(key,) for key in keys])
        _register_sources(self.root, self.sources())
        return len(keys)

    # Platforms ------------------------------------------------------------------------------

    def platform_folders(self) -> list[Path]:
        """The subfolders that are platforms: not hidden, not the database, not gamelist...; first those of
        the own roms folder, then those of each included collection that can be reached."""
        folders = _platform_children(self.root)
        twins = []
        for name, path in self.sources():
            children = _platform_children(path)
            # On Windows folders that differ only in case (MAME and mame on the NAS) stay out of an included
            # collection until they are fixed there: it reads now the one, now the other (Merkliste 50, rule 5).
            # Other systems keep them apart: there both come in, as two folders of one system (Merkliste 134).
            groups = case_twins(child.name for child in children) if sys.platform == "win32" else []
            twinned = {member for group in groups for member in group}
            twins += [[shown_key(source_prefix(name) + member) for member in group] for group in groups]
            folders += [child for child in children if child.name not in twinned]
        _left_out_twins[_same_key(self.root)] = twins
        return folders + self._distributed_folders()

    def _distributed_folders(self) -> list[Path]:
        """For each mixed folder spread over the platforms, its files per platform (Merkliste 68)."""
        from workbench_distribute import DistributedFolder, distribution

        found = []
        for key in self.distributed():
            directory = folder_path(self.root, key)
            if not directory.is_dir():
                continue
            found += [DistributedFolder(directory, platform=platform)
                      for platform in sorted(distribution(directory).platforms)]
        return found

    def forget_missing(self) -> list[str]:
        """The folder is what counts: drops every platform whose folder is gone, with its files, its
        changes by hand, its confirmed saves, its own settings and its "no games" mark. Nothing is
        dropped while the roms folder itself cannot be reached (a share that is offline, say); the same
        holds for each included collection on its own."""
        if not self.root.is_dir():
            return []
        listings: dict[Path, set[str]] = {}
        from workbench_ports import ports_folder

        sources = dict(self.sources())
        reached = {name: path.is_dir() for name, path in sources.items()}

        def present(folder: str) -> bool:
            """By its exact name, part by part: on Windows SFC would otherwise be found as sfc (a folder
            moved into sfc on Linux), and its files counted twice. A mixed folder's files of one platform
            (Merkliste 68) are there while the folder is spread."""
            from workbench_distribute import split_distributed

            distributed = split_distributed(split_key(folder)[1])
            if distributed is not None and not present_as_folder(folder):
                real = folder[:len(folder) - len(split_key(folder)[1])] + distributed[0]
                return real in spread and present_as_folder(real)
            return present_as_folder(folder)

        spread = set(self.distributed())

        def present_as_folder(folder: str) -> bool:
            parent = self.root
            source, folder = split_key(folder)
            if source is not None:
                if source not in sources:
                    return False  # the collection was taken out
                if not reached[source]:
                    return True  # unreachable: its platforms stay
                parent = sources[source]
            for part in folder.split("/"):
                if parent not in listings:
                    try:
                        with os.scandir(parent) as entries:
                            listings[parent] = {entry.name for entry in entries if entry.is_dir()}
                    except OSError:
                        listings[parent] = set()
                if part not in listings[parent]:
                    return False
                parent = parent / part
            # A folder of ports holds a game's data and is no folder of games any more: one integrated with an
            # earlier version goes with its ports folder again (Merkliste 144).
            return not ("/" in folder and ports_folder(parent.parent))

        gone = [folder for (folder,) in self._db.execute("SELECT folder FROM platforms") if not present(folder)]
        if gone:
            with self._db:  # files, zip members, saves and changes by hand go with it (ON DELETE CASCADE)
                self._db.executemany("DELETE FROM platforms WHERE folder = ?", [(folder,) for folder in gone])
                # A planned merge into a folder that is gone is taken back.
                self._db.executemany("UPDATE platforms SET merge_into = NULL, summary_key = NULL "
                                     "WHERE merge_into = ?", [(folder,) for folder in gone])
        return gone

    def _platform_id(self, folder: str, create: bool = True) -> int | None:
        row = self._db.execute("SELECT id FROM platforms WHERE folder = ?", (folder,)).fetchone()
        if row:
            return row[0]
        if not create:
            return None
        with self._db:
            return self._db.execute("INSERT INTO platforms (folder) VALUES (?)", (folder,)).lastrowid

    def platform(self, folder: str) -> PlatformRow:
        row = self._db.execute(
            "SELECT folder, last_scan, files, games, marked, summary_key, config_json, removed, info_points "
            "FROM platforms WHERE folder = ?", (folder,)).fetchone()
        if row is None:
            return PlatformRow(folder)
        return PlatformRow(*row[:6], has_own_config=row[6] is not None, removed=row[7], info_points=row[8])

    # Facts of a scan --------------------------------------------------------------------------

    def save_facts(self, folder: str, facts: list[FileFacts], when: datetime | None = None) -> None:
        """Replaces the facts of the platform with those of a scan, in one transaction."""
        platform_id = self._platform_id(folder)
        moment = (when or datetime.now()).isoformat(timespec="seconds")
        with self._db:
            self._db.execute("DELETE FROM files WHERE platform_id = ?", (platform_id,))
            for item in facts:
                self._insert_file(platform_id, item)
            self._db.execute("UPDATE platforms SET last_scan = ?, files = ?, summary_key = NULL WHERE id = ?",
                             (moment, len(facts), platform_id))

    def _insert_file(self, platform_id: int, item: FileFacts) -> None:
        file_id = self._db.execute(
            "INSERT INTO files (platform_id, name, size, mtime_ns, sha256, zip_error_kind, zip_error_text) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (platform_id, item.name, item.size, item.mtime_ns, item.sha256, item.zip_error_kind,
             item.zip_error_text)).lastrowid
        self._db.executemany(
            "INSERT INTO zip_members (file_id, position, name, size, sha256) VALUES (?, ?, ?, ?, ?)",
            [(file_id, position, member.name, member.size, member.sha256)
             for position, member in enumerate(item.members or [])])

    def load_facts(self, folder: str) -> list[FileFacts] | None:
        """The facts of the last scan, sorted by name; None if the platform was never scanned."""
        platform_id = self._platform_id(folder, create=False)
        if platform_id is None or self.platform(folder).last_scan is None:
            return None
        members: dict[int, list[ZipMember]] = {}
        for file_id, name, size, sha in self._db.execute(
                "SELECT m.file_id, m.name, m.size, m.sha256 FROM zip_members m JOIN files f ON f.id = m.file_id "
                "WHERE f.platform_id = ? ORDER BY m.file_id, m.position", (platform_id,)):
            members.setdefault(file_id, []).append(ZipMember(name, size, sha))
        facts = []
        for file_id, name, size, mtime, sha, error_kind, error_text in self._db.execute(
                "SELECT id, name, size, mtime_ns, sha256, zip_error_kind, zip_error_text FROM files "
                "WHERE platform_id = ?", (platform_id,)):
            item = FileFacts(name, size, mtime, sha256=sha, zip_error_kind=error_kind, zip_error_text=error_text)
            if item.is_zip and not error_kind:
                item.members = members.get(file_id, [])
            facts.append(item)
        return sorted(facts, key=lambda item: item.name.casefold())

    def file_stamps(self, folder: str) -> dict[str, tuple[int | None, int | None]]:
        """Name -> (size, change time) of the files of the last scan."""
        platform_id = self._platform_id(folder, create=False)
        if platform_id is None:
            return {}
        return {name: (size, mtime) for name, size, mtime in self._db.execute(
            "SELECT name, size, mtime_ns FROM files WHERE platform_id = ?", (platform_id,))}

    def state(self, directory: Path, stamps: dict | None = None, gamelist_stamp=_UNREAD) -> str:
        """no_games, not_scanned, current or changed: compares names, sizes and change times only (fast)."""
        directory = _path(directory)
        key = self.key(directory)
        if self.is_no_games(key):
            return OMITTED if self.is_omitted(key) else NO_GAMES
        if self.platform(key).last_scan is None:
            return NOT_SCANNED
        if stamps is None:
            stamps = _stamps(directory)
        if stamps != self.file_stamps(key):
            return CHANGED
        return CHANGED if gamelist_changed(self, directory, gamelist_stamp) else CURRENT

    def donor_checksums(self, folder: str) -> dict[str, tuple[tuple[int, int], dict[str, tuple]]]:
        """What is known of a donor folder's files: name -> ((size, mtime_ns), member -> (size, sha256 or None))."""
        known: dict[str, tuple[tuple[int, int], dict[str, tuple]]] = {}
        for name, member, member_size, size, mtime_ns, sha256 in self._db.execute(
                "SELECT name, member, member_size, size, mtime_ns, sha256 FROM donor_checksums WHERE folder = ?",
                (folder,)):
            known.setdefault(name, ((size, mtime_ns), {}))[1][member] = (member_size, sha256)
        return known

    def save_donor_checksums(self, folder: str, files: dict[str, tuple[tuple[int, int], dict[str, tuple]]]) -> None:
        """Keeps what was read of a donor's files (see donor_checksums); a file's old rows go."""
        if not files:
            return
        with self._db:
            self._db.executemany("DELETE FROM donor_checksums WHERE folder = ? AND name = ?",
                                 [(folder, name) for name in files])
            self._db.executemany(
                "INSERT INTO donor_checksums (folder, name, member, member_size, size, mtime_ns, sha256) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                [(folder, name, member, member_size, stamp[0], stamp[1], sha256)
                 for name, (stamp, members) in files.items()
                 for member, (member_size, sha256) in members.items()])

    def update_checksums(self, folder: str, checksums: dict[str, str]) -> None:
        """Keeps checksums of plain files that were computed while deciding."""
        platform_id = self._platform_id(folder, create=False)
        if platform_id is None or not checksums:
            return
        with self._db:
            self._db.executemany("UPDATE files SET sha256 = ? WHERE platform_id = ? AND name = ? AND sha256 IS NULL",
                                 [(sha, platform_id, name) for name, sha in checksums.items()])

    def remove_files(self, folder: str, names: list[str]) -> None:
        """Deleted files leave the database, so that no new scan is needed."""
        platform_id = self._platform_id(folder, create=False)
        if platform_id is None or not names:
            return
        with self._db:
            self._db.executemany("DELETE FROM files WHERE platform_id = ? AND name = ?",
                                 [(platform_id, name) for name in names])
            # Deleted is deleted: what was known about the game goes as well.
            for table in ("game_info", "media"):
                self._db.executemany(f"DELETE FROM {table} WHERE platform_id = ? AND rom = ?",
                                     [(platform_id, name) for name in names])
            self._db.execute("UPDATE platforms SET files = (SELECT COUNT(*) FROM files WHERE platform_id = ?), "
                             "summary_key = NULL WHERE id = ?", (platform_id, platform_id))

    def rename_file(self, folder: str, old: str, new: str, mtime_ns: int | None = None) -> None:
        platform_id = self._platform_id(folder, create=False)
        if platform_id is None:
            return
        with self._db:
            self._db.execute("UPDATE files SET name = ?, mtime_ns = COALESCE(?, mtime_ns) "
                             "WHERE platform_id = ? AND name = ?", (new, mtime_ns, platform_id, old))
            for table in ("game_info", "media"):
                self._db.execute(f"UPDATE {table} SET rom = ? WHERE platform_id = ? AND rom = ?",
                                 (new, platform_id, old))
            # A file kept by hand stays kept under its new name.
            self._db.execute("UPDATE manual_moves SET name = ?, mtime_ns = COALESCE(?, mtime_ns) "
                             "WHERE platform_id = ? AND name = ?", (new, mtime_ns, platform_id, old))
            self._db.execute("UPDATE platforms SET summary_key = NULL WHERE id = ?", (platform_id,))

    # Confirmed status or save files ------------------------------------------------------------

    def confirmed(self, folder: str) -> dict[str, int]:
        """File name -> size of the status or save files confirmed when deleting."""
        platform_id = self._platform_id(folder, create=False)
        if platform_id is None:
            return {}
        return dict(self._db.execute("SELECT name, size FROM confirmed_saves WHERE platform_id = ?", (platform_id,)))

    def add_confirmed(self, folder: str, files: dict[str, int]) -> None:
        platform_id = self._platform_id(folder)
        with self._db:
            self._db.executemany("INSERT OR REPLACE INTO confirmed_saves (platform_id, name, size) VALUES (?, ?, ?)",
                                 [(platform_id, name, size) for name, size in files.items()])

    # Changes by hand (k and x) -----------------------------------------------------------------

    def save_move(self, folder: str, name: str, size: int | None, mtime_ns: int | None, decision: str | None) -> None:
        """Remembers k ("keep") or x ("delete") for a file; None forgets it (the file is back where the rules put it)."""
        platform_id = self._platform_id(folder)
        with self._db:
            self._db.execute("DELETE FROM manual_moves WHERE platform_id = ? AND name = ?", (platform_id, name))
            if decision is not None:
                self._db.execute("INSERT INTO manual_moves (platform_id, name, size, mtime_ns, decision) "
                                 "VALUES (?, ?, ?, ?, ?)", (platform_id, name, size, mtime_ns, decision))

    def moves(self, folder: str) -> dict[str, tuple[int | None, int | None, str]]:
        platform_id = self._platform_id(folder, create=False)
        if platform_id is None:
            return {}
        return {name: (size, mtime, decision) for name, size, mtime, decision in self._db.execute(
            "SELECT name, size, mtime_ns, decision FROM manual_moves WHERE platform_id = ?", (platform_id,))}

    # What the gamelist.xml says ----------------------------------------------------------------

    def gamelist_record(self, folder: str) -> dict | None:
        """The gamelist.xml read last: stamp, number of entries, problems and notes; None if none."""
        platform_id = self._platform_id(folder, create=False)
        if platform_id is None:
            return None
        row = self._db.execute("SELECT size, mtime_ns, sha256, imported_at, provider_json, entries, problems_json, "
                               "notes_json, source FROM gamelist_files WHERE platform_id = ?", (platform_id,)).fetchone()
        if row is None:
            return None
        return {"size": row[0], "mtime_ns": row[1], "sha256": row[2], "imported_at": row[3],
                "provider": json.loads(row[4]) if row[4] else None, "entries": row[5],
                "problems": json.loads(row[6] or "[]"), "notes": json.loads(row[7] or "[]"), "source": row[8]}

    def set_gamelist_source(self, folder: str, source: str | None) -> None:
        """Where the gamelist.xml was read or written: None for the platform folder, else its full path."""
        platform_id = self._platform_id(folder)
        with self._db:
            self._db.execute("UPDATE gamelist_files SET source = ? WHERE platform_id = ?", (source, platform_id))

    def save_gamelist(self, folder: str, gamelist, stamp: tuple, sha256: str | None, media_stamps: dict,
                      when: datetime | None = None) -> None:
        """Takes over a checked gamelist: new values replace the old ones, except fields edited by hand.
        Entries the gamelist no longer has stay: the gamelist.xml is input, not the master."""
        from workbench_gamelist import COLUMNS, is_year

        platform_id = self._platform_id(folder)
        moment = (when or datetime.now()).isoformat(timespec="seconds")
        with self._db:
            if not gamelist.unreadable:
                edited, old_extra, donors, days = {}, {}, {}, {}
                for rom, value, extra_json, donor_json, days[rom] in self._db.execute(
                        "SELECT rom, edited_json, extra_json, donor_json, release_date FROM game_info "
                        "WHERE platform_id = ?", (platform_id,)):
                    edited[rom] = set(json.loads(value or "[]"))
                    old_extra[rom] = json.loads(extra_json or "[]")
                    donors[rom] = json.loads(donor_json or "{}")
                for entry in gamelist.entries:
                    keep = set(edited.get(entry.rom, set()))
                    donor = dict(donors.get(entry.rom, {}))
                    has_genreid = any(item[0] == "genreid" for item in entry.extra)
                    year = entry.values.get("release_date")
                    if "release_date" in donor and is_year(year) and (days.get(entry.rom) or "").startswith(year + "-"):
                        donor.setdefault(BEFORE, {})["release_date"] = year  # the donor's day of that year stays
                    before = donor.get(BEFORE) or {}
                    for column in list(donor):  # taken from another collection: stays unless the gamelist has it
                        if column == BEFORE:
                            continue
                        if column in before and entry.values.get(column) == before[column]:
                            keep.add(column)  # the longer text replaced just this: it stays
                        elif entry.values.get(column) not in (None, "") or (column == "genreid" and has_genreid):
                            del donor[column]
                            before.pop(column, None)  # the gamelist says something new: it wins
                        else:
                            keep.add(column)
                    if BEFORE in donor and not before:
                        del donor[BEFORE]
                    values = {column: entry.values.get(column) for column in COLUMNS if column not in keep}
                    values["donor_json"] = json.dumps(donor, ensure_ascii=False) if donor else None
                    extra = list(entry.extra)
                    if "genreid" in keep:  # a genre number set by hand (or taken from another collection) stays
                        extra = [item for item in extra if item[0] != "genreid"]
                        extra += [item for item in old_extra.get(entry.rom, []) if item[0] == "genreid"]
                    values.update(xml_id=entry.xml_id, created=0,
                                  extra_json=json.dumps(extra, ensure_ascii=False) if extra else None)
                    if "kind" not in keep:  # "no game" set by hand (n) stays
                        values["kind"] = entry.kind
                    names = ", ".join(values)
                    marks = ", ".join("?" * len(values))
                    updates = ", ".join(f"{name} = excluded.{name}" for name in values)
                    self._db.execute(f"INSERT INTO game_info (platform_id, rom, {names}) VALUES (?, ?, {marks}) "
                                     f"ON CONFLICT (platform_id, rom) DO UPDATE SET {updates}",
                                     (platform_id, entry.rom, *values.values()))
                    for category, path in entry.media:
                        size, mtime = media_stamps.get(path, (None, None))
                        self._db.execute("INSERT INTO media (platform_id, rom, category, path, origin, size, mtime_ns) "
                                         "VALUES (?, ?, ?, ?, 'gamelist', ?, ?) ON CONFLICT DO UPDATE SET "
                                         "size = excluded.size, mtime_ns = excluded.mtime_ns",
                                         (platform_id, entry.rom, category, path, size, mtime))
            entries = None if gamelist.unreadable else len(gamelist.entries)
            self._db.execute(
                "INSERT INTO gamelist_files (platform_id, size, mtime_ns, sha256, imported_at, provider_json, "
                "entries, problems_json, notes_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT (platform_id) DO UPDATE SET size = excluded.size, mtime_ns = excluded.mtime_ns, "
                "sha256 = excluded.sha256, imported_at = excluded.imported_at, "
                "provider_json = COALESCE(excluded.provider_json, provider_json), "
                "entries = excluded.entries, problems_json = excluded.problems_json, "
                "notes_json = excluded.notes_json",
                (platform_id, stamp[0], stamp[1], sha256, moment,
                 json.dumps(gamelist.provider, ensure_ascii=False) if gamelist.provider else None, entries,
                 json.dumps([item.as_dict() for item in gamelist.problems], ensure_ascii=False),
                 json.dumps([item.as_dict() for item in gamelist.notes], ensure_ascii=False)))

    def touch_gamelist(self, folder: str, stamp: tuple) -> None:
        """The gamelist.xml has a new change time but the same content: only the stamp is new."""
        platform_id = self._platform_id(folder)
        with self._db:
            self._db.execute("UPDATE gamelist_files SET size = ?, mtime_ns = ? WHERE platform_id = ?",
                             (stamp[0], stamp[1], platform_id))

    def forget_missing_info(self, folder: str, directory: Path, rom_names) -> None:
        """The folder is what counts: information on ROMs that are gone, and media whose file is gone, go."""
        platform_id = self._platform_id(folder, create=False)
        if platform_id is None:
            return
        directory = _path(directory)
        rom_names = set(rom_names)
        rows = self._db.execute("SELECT rom, kind FROM game_info WHERE platform_id = ?", (platform_id,)).fetchall()
        gone = [rom for rom, kind in rows
                if ((not (directory / rom).is_dir()) if kind == "folder" else rom not in rom_names)]
        known = {rom for rom, _kind in rows} - set(gone)
        media = self._db.execute("SELECT rom, category, path FROM media WHERE platform_id = ? "
                                 "AND origin <> 'donor'", (platform_id,)).fetchall()
        donor_media = self._db.execute("SELECT rom, category, path FROM media WHERE platform_id = ? "
                                       "AND origin = 'donor'", (platform_id,)).fetchall()
        listings: dict[Path, set] = {}

        def present(path: str) -> bool:  # one listing per folder, not a call per file (network drives)
            if Path(path).is_absolute():
                return Path(path).is_file()
            parent, _, file_name = path.rpartition("/")
            folder = directory / parent if parent else directory
            if folder not in listings:
                try:
                    with os.scandir(folder) as entries:
                        listings[folder] = {entry.name for entry in entries if entry.is_file()}
                except OSError:
                    listings[folder] = set()
            return file_name in listings[folder]

        lost = [(rom, category, path) for rom, category, path in media
                if (rom is not None and rom not in known) or not present(path)]
        lost += [(rom, category, path) for rom, category, path in donor_media if rom is not None and rom not in known]
        if not gone and not lost:
            return
        with self._db:
            self._db.executemany("DELETE FROM game_info WHERE platform_id = ? AND rom = ?",
                                 [(platform_id, rom) for rom in gone])
            self._db.executemany("DELETE FROM media WHERE platform_id = ? AND rom IS ? AND category = ? "
                                 "AND path = ?", [(platform_id, *item) for item in lost])

    def info_count(self, folder: str) -> int:
        """ROMs of the list with information: from the gamelist.xml, or an empty entry with media found."""
        return len(self.info_roms(folder))

    def game_names(self, folder: str) -> dict[str, str]:
        """rom -> its name in the gamelist.xml (also from a donor, a scraper or edited by hand); not the
        names made from a file name, those say nothing the file name does not, and not Skraper's mark
        for files that are no game ("ZZZ(notgame):#NONGAME"), which many different files share."""
        platform_id = self._platform_id(folder, create=False)
        if platform_id is None:
            return {}
        return {rom: name for rom, name in self._db.execute(
            "SELECT rom, name FROM game_info WHERE platform_id = ? AND kind = 'game' AND created = 0 "
            "AND name IS NOT NULL AND name != '' AND name NOT LIKE 'ZZZ(notgame)%'", (platform_id,))}

    def scraper_no_games(self, folder: str) -> set[str]:
        """The roms a scraper named "ZZZ(notgame)..." (Skraper: no game), except BIOS files, which games need:
        a known BIOS (is_bios), "bios" in the file name or in the scraper's name ("ZZZ(notgame):Konami Viper Bios")."""
        from workbench_gamelist import is_bios

        platform_id = self._platform_id(folder, create=False)
        if platform_id is None:
            return set()
        return {rom for rom, name, kind in self._db.execute(
            "SELECT rom, name, kind FROM game_info WHERE platform_id = ? AND name LIKE 'ZZZ(notgame)%'", (platform_id,))
            if kind == "game" and not is_bios(rom) and "bios" not in rom.casefold() and "bios" not in name.casefold()}

    def no_games_of(self, folder: str) -> set[str]:
        """The files of a platform that are no game."""
        return {rom for (rom,) in self._db.execute("SELECT rom FROM game_info WHERE kind = 'no_game' AND "
                                                   "platform_id = ?", (self._platform_id(folder, create=False),))}

    def metadata_points(self, folder: str) -> dict[str, int]:
        """rom -> its metadata points (see METADATA_WEIGHTS), for the ROMs of the list that have any."""
        platform_id = self._platform_id(folder, create=False)
        if platform_id is None:
            return {}
        media: dict[str, set[str]] = {}
        for rom, category in self._db.execute("SELECT rom, category FROM media WHERE platform_id = ? "
                                              "AND rom IS NOT NULL", (platform_id,)):
            media.setdefault(rom, set()).add(category.casefold())
        points = {}
        for rom, *values, extra in self._db.execute(
                "SELECT rom, description, rating, release_date, developer, publisher, genre, players, extra_json "
                "FROM game_info WHERE platform_id = ? AND kind = 'game'", (platform_id,)):
            fields = dict(zip(("description", "rating", "release_date", "developer", "publisher", "genre",
                               "players"), values))
            if not fields["genre"] and extra and '"genreid"' in extra:
                fields["genre"] = "genreid"  # a Recalbox genre number counts as a genre
            score = metadata_score(fields, media.get(rom, set()))
            if score:
                points[rom] = score
        return points

    def info_roms(self, folder: str) -> set[str]:
        """The ROMs of the list with information (see info_count)."""
        platform_id = self._platform_id(folder, create=False)
        if platform_id is None:
            return set()
        return {rom for (rom,) in self._db.execute(
            "SELECT rom FROM game_info g WHERE g.platform_id = ? AND g.kind = 'game' AND (g.created = 0 OR "
            "EXISTS (SELECT 1 FROM media m WHERE m.platform_id = g.platform_id AND m.rom = g.rom))",
            (platform_id,))}

    def ensure_entries(self, folder: str, rom_names) -> set[str]:
        """Every ROM of the list gets a row: an empty entry for a game, "no game" for a BIOS file.
        Returns the ROMs that are no game."""
        from workbench_gamelist import is_bios, title_of

        platform_id = self._platform_id(folder)
        rows = dict(self._db.execute("SELECT rom, kind FROM game_info WHERE platform_id = ?", (platform_id,)))
        from workbench_gamelist import is_frontend_helper, is_side_file

        new = []
        # an empty file is no game (menu.ldb of ArkOS, 0 bytes; Merkliste 45): the sizes of the last scan
        empty = {name for (name,) in self._db.execute(
            "SELECT name FROM files WHERE platform_id = ? AND size = 0", (platform_id,))}
        # known as a game before helper, side and empty files counted as no game (Scan_for_new_games.alg,
        # Title.srm, menu.ldb)
        helpers = [rom for rom in rom_names if rows.get(rom) == "game" and (
            is_frontend_helper(rom) or is_side_file(rom) or is_document(rom) or rom in empty)]
        if helpers:  # known as a game before helper files counted as no game (Scan_for_new_games.alg)
            with self._db:
                self._db.executemany("UPDATE game_info SET kind = 'no_game' WHERE platform_id = ? AND rom = ?",
                                     [(platform_id, rom) for rom in helpers])
            rows.update((rom, "no_game") for rom in helpers)
        for rom in rom_names:
            if rom in rows:
                continue
            kind = "no_game" if is_bios(rom) or is_side_file(rom) or is_document(rom) or rom in empty else "game"
            rows[rom] = kind
            new.append((platform_id, rom, kind, None if kind == "no_game" else title_of(rom)))
        if new:
            with self._db:
                self._db.executemany("INSERT INTO game_info (platform_id, rom, kind, name, created) "
                                     "VALUES (?, ?, ?, ?, 1)", new)
        return {rom for rom, kind in rows.items() if kind == "no_game"}

    def set_no_game(self, folder: str, rom: str, no_game: bool) -> None:
        """n in the list: the file is no game (a BIOS file, say), or is one again. Kept against later imports."""
        from workbench_gamelist import title_of

        platform_id = self._platform_id(folder)
        row = self._db.execute("SELECT edited_json, created, name FROM game_info WHERE platform_id = ? AND rom = ?",
                               (platform_id, rom)).fetchone()
        with self._db:
            if row is None:
                self._db.execute("INSERT INTO game_info (platform_id, rom, kind, name, created) VALUES (?, ?, ?, ?, 1)",
                                 (platform_id, rom, "game", title_of(rom)))
                row = (None, 1, title_of(rom))
            edited = set(json.loads(row[0] or "[]"))
            if no_game:
                edited.add("kind")
                self._db.execute("DELETE FROM media WHERE platform_id = ? AND rom = ? "
                                 "AND origin IN ('found', 'equivalent')",
                                 (platform_id, rom))
            else:
                edited.discard("kind")
            name = row[2] if row[2] or not row[1] else title_of(rom)
            self._db.execute("UPDATE game_info SET kind = ?, edited_json = ?, name = ? WHERE platform_id = ? AND rom = ?",
                             ("no_game" if no_game else "game", json.dumps(sorted(edited)) if edited else None, name,
                              platform_id, rom))

    def inherited_media(self, folder: str, heirs: dict) -> list[tuple[str, str, str]]:
        """(heir, category, path): a deleted ROM's media that a remaining file of the same game takes
        over, because it has none of that category. heirs: deleted ROM -> the game's remaining files."""
        platform_id = self._platform_id(folder, create=False)
        if platform_id is None or not heirs:
            return []
        rows = self._db.execute("SELECT rom, category, path FROM media WHERE platform_id = ? AND rom IS NOT NULL "
                                "ORDER BY rom, category, path", (platform_id,)).fetchall()
        have = {(rom, category) for rom, category, _path in rows}
        inherited = []
        for rom, category, path in rows:
            for heir in heirs.get(rom, ()):
                if (heir, category) not in have and not Path(path).is_absolute():
                    inherited.append((heir, category, path))
                    have.add((heir, category))
                    break
        return inherited

    def media_only_of(self, folder: str, roms, heirs: dict | None = None) -> list[str]:
        """The media files (inside the platform folder) that belong to these ROMs and to no other one,
        and that no remaining file of the same game takes over (heirs, see inherited_media)."""
        platform_id = self._platform_id(folder, create=False)
        if platform_id is None or not roms:
            return []
        gone = set(roms)
        rows = self._db.execute("SELECT rom, path FROM media WHERE platform_id = ? AND rom IS NOT NULL",
                                (platform_id,)).fetchall()
        used_elsewhere = {path for rom, path in rows if rom not in gone}
        used_elsewhere |= {path for _heir, _category, path in self.inherited_media(folder, heirs or {})}
        return sorted({path for rom, path in rows
                       if rom in gone and path not in used_elsewhere and not Path(path).is_absolute()})

    def rename_media(self, folder: str, directory: Path, old: str, new: str) -> tuple[int, list[str]]:
        """Renames the media named after a ROM with it: "001 Game-image.png" with "001 Game.nes".
        A medium another ROM uses too, or whose new name is taken, stays. Returns (renamed, errors)."""
        platform_id = self._platform_id(folder, create=False)
        if platform_id is None:
            return 0, []
        old_stem, new_stem = Path(old).stem, Path(new).stem
        rows = self._db.execute("SELECT rom, path FROM media WHERE platform_id = ?", (platform_id,)).fetchall()
        mine = sorted({path for rom, path in rows if rom == old})
        others = {path for rom, path in rows if rom != old}
        count, errors = 0, []
        for path in mine:
            medium = Path(path)
            name = medium.name
            rest = name[len(old_stem):]
            if (medium.is_absolute() or path in others or not name.casefold().startswith(old_stem.casefold())
                    or not rest or rest[0] not in "-._"):
                continue
            target = medium.parent / (new_stem + rest)
            if (directory / target).exists():
                errors.append(tr_error("error.rename_exists", name=name, new=target.name))
                continue
            try:
                (directory / medium).rename(directory / target)
            except OSError as error:
                errors.append(f"{path}: {error}")
                continue
            with self._db:
                self._db.execute("UPDATE media SET path = ? WHERE platform_id = ? AND path = ?",
                                 (target.as_posix(), platform_id, path))
            count += 1
        return count, errors

    def save_edits(self, folder: str, rom: str, values: dict) -> list[str]:
        """Fields changed by hand: stored and kept against later imports of the gamelist.xml.
        An empty entry becomes a real one. Returns the columns that changed."""
        from workbench_gamelist import is_year, title_of

        platform_id = self._platform_id(folder)
        values = dict(values)
        genre = values.pop("genreid", ...)  # a further field (extra), not a column
        row = self._db.execute("SELECT edited_json FROM game_info WHERE platform_id = ? AND rom = ?",
                               (platform_id, rom)).fetchone()
        with self._db:
            if row is None:
                self._db.execute("INSERT INTO game_info (platform_id, rom, kind, name, created) VALUES (?, ?, 'game', ?, 1)",
                                 (platform_id, rom, title_of(rom)))
                row = (None,)
            current = self._db.execute(f"SELECT {', '.join(values)} FROM game_info WHERE platform_id = ? AND rom = ?",
                                       (platform_id, rom)).fetchone()
            for column, old in zip(values, current):  # the form makes a day of a year: not touched, it stays one
                if column == "release_date" and is_year(old) and values[column] == f"{old}-01-01":
                    values[column] = old
            changed = [column for column, old in zip(values, current) if values[column] != old
                       and not (values[column] in (0, None) and old in (0, None))]
            extra = json.loads(self._db.execute("SELECT extra_json FROM game_info WHERE platform_id = ? AND rom = ?",
                                                (platform_id, rom)).fetchone()[0] or "[]")
            if genre is not ...:
                old = next((str(text).strip() for tag, text, _attributes in extra if tag == "genreid"), None)
                new = None if genre is None else str(int(genre))
                if old != new:
                    extra = [item for item in extra if item[0] != "genreid"]
                    if new is not None:
                        extra.append(["genreid", new, {}])
                    changed.append("genreid")
            if not changed:
                return []
            edited = set(json.loads(row[0] or "[]")) | set(changed)
            columns = [column for column in changed if column != "genreid"]
            assignments = "".join(f"{column} = ?, " for column in columns)
            self._db.execute(f"UPDATE game_info SET {assignments}extra_json = ?, edited_json = ?, created = 0 "
                             "WHERE platform_id = ? AND rom = ?",
                             (*(values[column] for column in columns),
                              json.dumps(extra, ensure_ascii=False) if extra else None, json.dumps(sorted(edited)),
                              platform_id, rom))
        return changed

    def forget_media(self, folder: str, paths) -> None:
        """Media files that were deleted: their rows go."""
        platform_id = self._platform_id(folder, create=False)
        if platform_id is None:
            return
        with self._db:
            self._db.executemany("DELETE FROM media WHERE platform_id = ? AND path = ?",
                                 [(platform_id, path) for path in paths])

    def gamelist_media_paths(self, folder: str) -> set[str]:
        platform_id = self._platform_id(folder, create=False)
        if platform_id is None:
            return set()
        return {path for (path,) in self._db.execute(
            "SELECT path FROM media WHERE platform_id = ? AND origin = 'gamelist'", (platform_id,))}

    def save_found_media(self, folder: str, found) -> None:
        """The media found in the subfolders replace those found before; the gamelist's links stay."""
        platform_id = self._platform_id(folder)
        with self._db:
            self._db.execute("DELETE FROM media WHERE platform_id = ? AND origin IN ('found', 'equivalent')",
                             (platform_id,))
            self._db.executemany(
                "INSERT OR IGNORE INTO media (platform_id, rom, category, path, origin, size, mtime_ns) "
                "VALUES (?, ?, ?, ?, 'found', ?, ?)",
                [(platform_id, rom, category, path, *stamp) for rom, category, path, stamp in found.assigned]
                + [(platform_id, None, category, path, *stamp) for category, path, stamp in found.unassigned])
            self._db.executemany(
                "INSERT OR IGNORE INTO media (platform_id, rom, category, path, origin, size, mtime_ns) "
                "VALUES (?, ?, ?, ?, 'equivalent', ?, ?)",
                [(platform_id, rom, category, path, *stamp) for rom, category, path, stamp in found.equivalent])

    def media_folders(self, folders) -> set[Path]:
        """The folders the media of these platform folders lie in (for reading their listings beforehand)."""
        from workbench_export import _source_of

        found: set[Path] = set()
        for folder in folders:
            platform_id = self._platform_id(folder, create=False)
            if platform_id is None:
                continue
            # relative to the folder (./images/x.png) or absolute (a medium of another collection, of Scraped)
            parents = {os.path.dirname(path) for (path,) in self._db.execute(
                "SELECT DISTINCT path FROM media WHERE platform_id = ?", (platform_id,))}
            found |= {_source_of(self.root, folder, os.path.join(parent, "x")).parent for parent in parents}
        return found

    def media_counts(self, folder: str) -> tuple[int, int]:
        """(media files assigned to a ROM, media files without one)."""
        platform_id = self._platform_id(folder, create=False)
        if platform_id is None:
            return 0, 0
        assigned = self._db.execute("SELECT COUNT(DISTINCT path) FROM media WHERE platform_id = ? AND rom IS NOT NULL",
                                    (platform_id,)).fetchone()[0]
        unassigned = self._db.execute("SELECT COUNT(*) FROM media WHERE platform_id = ? AND rom IS NULL",
                                      (platform_id,)).fetchone()[0]
        return assigned, unassigned

    def game_info(self, folder: str) -> dict[str, dict]:
        """rom -> its information: the columns, extra, xml_id, created and media by category."""
        from workbench_gamelist import COLUMNS

        platform_id = self._platform_id(folder, create=False)
        if platform_id is None:
            return {}
        info = {}
        for row in self._db.execute(f"SELECT rom, kind, {', '.join(COLUMNS)}, xml_id, extra_json, created, "
                                    "edited_json, donor_json FROM game_info WHERE platform_id = ?", (platform_id,)):
            values = dict(zip(COLUMNS, row[2:2 + len(COLUMNS)]))
            donor = json.loads(row[-1] or "{}")
            values.update(rom=row[0], kind=row[1], xml_id=row[-5], extra=json.loads(row[-4] or "[]"), scraped=None,
                          created=bool(row[-3]), edited=set(json.loads(row[-2] or "[]")) - {"kind"}, media={},
                          before=donor.pop(BEFORE, {}), donor=donor)  # donor: column -> where it came from
            info[row[0]] = values
        for rom, category, path in self._db.execute("SELECT rom, category, path FROM media WHERE platform_id = ? "
                                                    "ORDER BY category, path", (platform_id,)):
            if rom in info:
                info[rom]["media"].setdefault(category, []).append(path)
        for rom, path in self._put_last(platform_id):
            for paths in info[rom]["media"].values() if rom in info else ():
                if path in paths:
                    paths.append(paths.pop(paths.index(path)))
        days = None  # read only where something came from ScreenScraper
        for values in info.values():
            sources = [*values["donor"].values(), *(path for paths in values["media"].values() for path in paths)]
            if any("ScreenScraper" in str(source) for source in sources):
                days = self.scraper_days() if days is None else days
                values["scraped"] = scraped_on(sources, days)
        return info

    def put_last(self, folder: str, rom: str, paths: list[str]) -> None:
        """These media of a game show something else than they should (workbench_picture): from now on every other
        one of the same category goes before them. The caller commits."""
        self._db.execute("CREATE TABLE IF NOT EXISTS media_last (platform_id INTEGER, rom TEXT, path TEXT, "
                         "PRIMARY KEY (platform_id, rom, path))")
        self._db.executemany("INSERT OR IGNORE INTO media_last VALUES (?, ?, ?)",
                             [(self._platform_id(folder), rom, path) for path in paths])

    def _put_last(self, platform_id: int) -> list[tuple[str, str]]:
        try:
            return self._db.execute("SELECT rom, path FROM media_last WHERE platform_id = ?", (platform_id,)).fetchall()
        except sqlite3.OperationalError:  # no picture was ever replaced: no such table
            return []

    def scraper_days(self) -> dict[tuple[str, str], str]:
        """(system, game) at ScreenScraper -> when it was asked for last ("2026-12-28T16:36:26")."""
        try:
            return {(str(system), str(game)): asked for system, game, asked in self._db.execute(
                "SELECT system, game, MAX(asked) FROM scraper_answers WHERE game IS NOT NULL GROUP BY system, game")}
        except sqlite3.OperationalError:  # nothing was ever scraped: no such table
            return {}

    # The golden copy ---------------------------------------------------------------------------

    def golden_files(self) -> dict[str, tuple[str, str, int | None, int | None]]:
        """The golden copy's own files: path -> (platform folder, source, size, mtime_ns)."""
        return {row[0]: tuple(row[1:]) for row in self._db.execute(
            "SELECT path, folder, source, size, mtime_ns FROM golden_files")}

    def locked_games(self) -> set[str]:
        """The games of the golden copy locked by hand: their paths there ("nes/Contra (USA).nes")."""
        return {path for (path,) in self._db.execute("SELECT path FROM locked_games")}

    def set_locked(self, path: str, locked: bool) -> None:
        with self._db:
            if locked:
                self._db.execute("INSERT OR IGNORE INTO locked_games (path) VALUES (?)", (path,))
            else:
                self._db.execute("DELETE FROM locked_games WHERE path = ?", (path,))

    def set_locked_games(self, paths, locked: bool) -> None:
        """The same for many games in one step: on a NAS every step of its own takes its time."""
        with self._db:
            self._db.executemany("INSERT OR IGNORE INTO locked_games (path) VALUES (?)" if locked else
                                 "DELETE FROM locked_games WHERE path = ?", [(path,) for path in paths])

    def set_golden_file(self, path: str, folder: str, source: str, size: int | None, mtime_ns: int | None) -> None:
        with self._db:
            self._db.execute("INSERT OR REPLACE INTO golden_files (path, folder, source, size, mtime_ns) "
                             "VALUES (?, ?, ?, ?, ?)", (path, folder, source, size, mtime_ns))

    def drop_golden_file(self, path: str) -> None:
        with self._db:
            self._db.execute("DELETE FROM golden_files WHERE path = ?", (path,))

    def golden_key(self, folder: str, config: Config) -> str:
        """What a platform's golden copy depends on: the settings, the scanned files, the changes by hand,
        the game information and media and the system. Another key: the golden copy is out of date."""
        from workbench_numbers import key_rows

        platform_id = self._platform_id(folder, create=False)
        digest = hashlib.sha256(config_key(config).encode("utf-8"))
        digest.update(repr(self.assigned_system(folder)).encode("utf-8"))
        if platform_id is not None:
            for query in ("SELECT name, size, mtime_ns FROM files WHERE platform_id = ? ORDER BY name",
                          "SELECT name, size, mtime_ns, decision FROM manual_moves WHERE platform_id = ? ORDER BY name",
                          "SELECT * FROM game_info WHERE platform_id = ? ORDER BY rom",
                          # a kept donor medium by its place in the donor: keeping it changes nothing (Merkliste 66)
                          "SELECT rom, category, COALESCE(kept_from, path) AS place FROM media WHERE platform_id = ? "
                          "ORDER BY rom, category, place"):
                for row in self._db.execute(query, (platform_id,)):
                    digest.update(repr(row).encode("utf-8"))
        for row in key_rows(self, folder):  # the list numbers kept on request (Merkliste 146)
            digest.update(repr(row).encode("utf-8"))
        from workbench_dat import effect_of

        effect = effect_of(self, folder)
        if effect:  # only where the lists changed what stays: checking alone outdates no golden copy (P1)
            digest.update(effect.encode("utf-8"))
        return digest.hexdigest()

    def members_golden_key(self, folder: str, config: Config) -> str:
        """golden_key over the folders of a planned merge and the planned name: a change in any counts."""
        folders = self.members(folder)
        if len(folders) == 1 and self.golden_name(folder) is None:
            return self.golden_key(folder, config)
        digest = hashlib.sha256(repr(self.golden_name(folder)).encode("utf-8"))
        for member in folders:
            digest.update(f"{member}\t{self.golden_key(member, config)}\n".encode("utf-8"))
        return digest.hexdigest()

    def save_golden_key(self, folder: str, key: str, built: str) -> None:
        with self._db:
            self._db.execute("INSERT OR REPLACE INTO golden_platforms (folder, key, built) VALUES (?, ?, ?)",
                             (folder, key, built))

    def golden_keys(self) -> dict[str, str]:
        return dict(self._db.execute("SELECT folder, key FROM golden_platforms"))

    # Summary for the overview ------------------------------------------------------------------

    def save_summary(self, folder: str, games: int, marked: int, removed: int | None = None,
                     info_points: int | None = None, *, key: str, found: str | None = None) -> None:
        """The numbers of the overview, with the settings and information (key) they were computed with. found:
        the platform's games for the search (workbench_search.pack)."""
        platform_id = self._platform_id(folder)
        with self._db:
            self._db.execute("UPDATE platforms SET games = ?, marked = ?, removed = ?, info_points = ?, "
                             "summary_key = ? WHERE id = ?", (games, marked, removed, info_points, key, platform_id))
            if found is not None:
                self._db.execute("INSERT OR REPLACE INTO found_games (platform_id, summary_key, games) "
                                 "VALUES (?, ?, ?)", (platform_id, key, found))

    def found_games(self) -> dict[str, str]:
        """platform -> its games for the search, of every platform whose numbers are known."""
        return dict(self._db.execute(
            "SELECT folder, found_games.games FROM found_games JOIN platforms ON platforms.id = platform_id "
            "WHERE found_games.summary_key = platforms.summary_key AND substr(found_games.games, -3) = ?",
            (_packed_end(),)))

    def games_found(self, folder: str) -> str | None:
        """found_games of one platform."""
        row = self._db.execute(
            "SELECT found_games.games FROM found_games JOIN platforms ON platforms.id = platform_id WHERE folder = ? "
            "AND found_games.summary_key = platforms.summary_key AND substr(found_games.games, -3) = ?",
            (folder, _packed_end())).fetchone()
        return row[0] if row else None

    def knows_games(self, folder: str, key: str) -> bool:
        return self._db.execute(
            "SELECT 1 FROM found_games JOIN platforms ON platforms.id = platform_id WHERE folder = ? "
            "AND found_games.summary_key = ? AND substr(found_games.games, -3) = ?",
            (folder, key, _packed_end())).fetchone() is not None

    # Enriching from another collection -----------------------------------------------------------

    def enrich(self, folder: str, rom: str, values: dict, genreid: str | None, media: list, source: str,
               origin: str = "found", replaces: dict | None = None) -> None:
        """Fills empty fields of a ROM's entry (creating it if needed) and records where they came from.

        values: column -> value; genreid: the genre number for the extra tags; media: [(category, path)],
        relative to the platform folder or absolute (a file in the donor, origin "donor"). replaces: column ->
        our value a longer one replaces; kept (under "_before"), so that discarding brings it back. The caller
        commits (one transaction per platform: on a network drive every commit costs time).
        """
        from workbench_gamelist import plausible_date

        if values.get("release_date") and plausible_date(values["release_date"]) is None:
            values = {column: value for column, value in values.items() if column != "release_date"}
        platform_id = self._platform_id(folder)
        row = self._db.execute("SELECT extra_json, donor_json FROM game_info WHERE platform_id = ? AND rom = ?",
                               (platform_id, rom)).fetchone()
        if row is None:
            from workbench_gamelist import title_of

            self._db.execute("INSERT INTO game_info (platform_id, rom, kind, name, created) VALUES (?, ?, 'game', ?, 1)",
                             (platform_id, rom, title_of(rom)))
            row = (None, None)
        extra = json.loads(row[0] or "[]")
        donor = json.loads(row[1] or "{}")
        donor.update({column: source for column in values})
        for column, before in (replaces or {}).items():
            donor.setdefault(BEFORE, {}).setdefault(column, before)  # the collection's own, not a donor's
        if genreid is not None:
            extra.append(["genreid", genreid, {}])
            donor["genreid"] = source
        assignments = "".join(f"{column} = ?, " for column in values)
        self._db.execute(f"UPDATE game_info SET {assignments}extra_json = ?, donor_json = ?, "
                         f"created = CASE WHEN ? THEN 0 ELSE created END WHERE platform_id = ? AND rom = ?",
                         (*values.values(), json.dumps(extra, ensure_ascii=False) if extra else None,
                          json.dumps(donor, ensure_ascii=False) if donor else None,
                          bool(values or genreid is not None), platform_id, rom))
        for category, path in media:
            self._db.execute("INSERT OR IGNORE INTO media (platform_id, rom, category, path, origin) "
                             "VALUES (?, ?, ?, ?, ?)", (platform_id, rom, category, path, origin))
        self._db.execute("UPDATE platforms SET summary_key = NULL WHERE id = ?", (platform_id,))

    def _donor_rows(self, name: str, folder: str, game: tuple[str, str] | None = None):
        """The fields (rowid, platform, rom, donor dict, its columns from the donor) and the media rows
        (rowid) that enriching from the donor folder (its name, its absolute path) left. game: only those of
        one game, (folder, rom)."""
        prefix = name + "/"
        fields = []
        only = (self._platform_id(game[0], create=False), game[1]) if game is not None else None
        for rowid, platform_id, rom, donor_json in self._db.execute(
                "SELECT rowid, platform_id, rom, donor_json FROM game_info WHERE donor_json IS NOT NULL"):
            if only is not None and (platform_id, rom) != only:
                continue
            donor = json.loads(donor_json or "{}")
            columns = [column for column, source in donor.items() if str(source).startswith(prefix)]
            if columns:
                fields.append((rowid, platform_id, rom, donor, columns))
        start = folder.replace("\\", "/").rstrip("/").casefold() + "/"
        media = [rowid for rowid, path, *place in self._db.execute(  # a kept one by where it was in the donor
            "SELECT rowid, COALESCE(kept_from, path), platform_id, rom FROM media WHERE origin = 'donor'")
            if path.replace("\\", "/").casefold().startswith(start) and (only is None or tuple(place) == only)]
        return fields, media

    def donor_media_to_keep(self) -> list[str]:
        """The media enriching took from another collection that are still there and nowhere else: their
        paths in the donor (Merkliste 66). A copy already in the game repository is not among them."""
        inside = str(self.repository.folder.absolute()).replace("\\", "/").rstrip("/").casefold() + "/"
        return sorted({path for (path,) in self._db.execute(
            "SELECT DISTINCT path FROM media WHERE origin = 'donor' AND kept_from IS NULL")
            if not path.replace("\\", "/").casefold().startswith(inside)})

    def keep_donor_medium(self, path: str, kept: str, source_key: str, kept_key: str) -> None:
        """A donor's medium copied to kept: the media rows and the golden copy's files built from it name
        the copy from now on; kept_from remembers the donor's place (discarding the donor finds it)."""
        self._db.execute("UPDATE OR IGNORE media SET path = ?, kept_from = ? WHERE origin = 'donor' AND path = ?",
                         (kept, path, path))
        self._db.execute("DELETE FROM media WHERE origin = 'donor' AND path = ?", (path,))  # a twin of a kept row
        self._db.execute("UPDATE golden_files SET source = ? WHERE source = ?", (kept_key, source_key))

    def enrichment_of(self, name: str, folder: str) -> tuple[int, int]:
        fields, media = self._donor_rows(name, folder)
        return len(fields), len(media)

    def donor_games(self, name: str, folder: str) -> list[tuple[str, str]]:
        """The games, (folder, rom), that have fields or media from the donor."""
        fields, media = self._donor_rows(name, folder)
        games = {(platform_id, rom) for _rowid, platform_id, rom, *_rest in fields}
        for rowid in media:
            games.add(self._db.execute("SELECT platform_id, rom FROM media WHERE rowid = ?", (rowid,)).fetchone())
        folders = dict(self._db.execute("SELECT id, folder FROM platforms"))
        return sorted((folders[platform_id], rom) for platform_id, rom in games)

    def discard_enrichment(self, name: str, folder: str, game: tuple[str, str] | None = None) -> tuple[int, int]:
        from workbench_gamelist import title_of

        fields, media = self._donor_rows(name, folder, game)
        with self._db:
            self._db.executemany("UPDATE platforms SET summary_key = NULL WHERE id = "
                                 "(SELECT platform_id FROM media WHERE rowid = ?)", [(rowid,) for rowid in media])
            for rowid, platform_id, rom, donor, columns in fields:
                row = self._db.execute("SELECT created, extra_json, edited_json FROM game_info WHERE rowid = ?",
                                       (rowid,)).fetchone()
                edited = set(json.loads(row[2] or "[]"))
                extra = json.loads(row[1] or "[]")
                values = {}
                before = donor.get(BEFORE) or {}
                for column in columns:
                    del donor[column]
                    if column in edited:
                        continue
                    if column in before:  # a longer text replaced ours: ours again
                        values[column] = before.pop(column)
                    elif column == "genreid":
                        extra = [item for item in extra if item[0] != "genreid"]
                    elif column == "name":  # only an entry it created got its name: the file's title again
                        values[column] = title_of(rom)
                        values["created"] = 1
                    else:
                        values[column] = None
                if BEFORE in donor and not donor[BEFORE]:
                    del donor[BEFORE]
                assignments = "".join(f"{column} = ?, " for column in values)
                self._db.execute(f"UPDATE game_info SET {assignments}extra_json = ?, donor_json = ? WHERE rowid = ?",
                                 (*values.values(), json.dumps(extra, ensure_ascii=False) if extra else None,
                                  json.dumps(donor, ensure_ascii=False) if donor else None, rowid))
                self._db.execute("UPDATE platforms SET summary_key = NULL WHERE id = ?", (platform_id,))
            kept = {row[0] for rowid in media for row in self._db.execute(
                "SELECT path FROM media WHERE rowid = ? AND kept_from IS NOT NULL", (rowid,))}
            self._db.executemany("DELETE FROM media WHERE rowid = ?", [(rowid,) for rowid in media])
            for path in kept:  # a kept copy nothing uses any more goes too
                if self._db.execute("SELECT 1 FROM media WHERE path = ? LIMIT 1", (path,)).fetchone() is None:
                    try:
                        Path(path).unlink()
                    except OSError:
                        pass
        return len(fields), len(media)

    # Merging two platforms -----------------------------------------------------------------------

    # The plan: merges (j, v) and names (F2) for the golden copy -----------------------------------

    def merges(self) -> dict[str, str]:
        """folder -> the folder it goes into in the golden copy (j, v)."""
        return dict(self._db.execute("SELECT folder, merge_into FROM platforms WHERE merge_into IS NOT NULL"))

    def plan_merge(self, folder: str, target: str | None) -> None:
        """folder goes into target in the golden copy; None takes the merge back. The folders that went
        into folder go into target with it: a plan never has chains."""
        platform_id = self._platform_id(folder, create=target is not None)
        if platform_id is None:
            return
        before = self.merge_target(folder)
        with self._db:
            self._db.execute("UPDATE platforms SET merge_into = ?, summary_key = NULL WHERE id = ?",
                             (target, platform_id))
            if target is not None:  # merged again: no longer kept apart
                self._db.execute("UPDATE platforms SET apart = 0 WHERE id = ?", (platform_id,))
            if target is None and before is not None:  # its integrated collection subfolders come back with it
                self._db.execute("UPDATE platforms SET merge_into = ?, summary_key = NULL WHERE merge_into = ? "
                                 "AND substr(folder, 1, ?) = ?", (folder, before, len(folder) + 1, folder + "/"))
            if target is not None:
                self._db.execute("UPDATE platforms SET merge_into = ?, summary_key = NULL WHERE merge_into = ?",
                                 (target, folder))
                self._platform_id(target)
            self._db.execute("UPDATE platforms SET summary_key = NULL WHERE folder = ? OR folder = ?",
                             (target or "", folder))

    def is_apart(self, folder: str) -> bool:
        row = self._db.execute("SELECT apart FROM platforms WHERE folder = ?", (folder,)).fetchone()
        return bool(row and row[0])

    def set_apart(self, folder: str, apart: bool) -> None:
        platform_id = self._platform_id(folder, create=apart)
        if platform_id is not None:
            with self._db:
                self._db.execute("UPDATE platforms SET apart = ? WHERE id = ?", (int(apart), platform_id))

    def merge_target(self, folder: str) -> str | None:
        row = self._db.execute("SELECT merge_into FROM platforms WHERE folder = ?", (folder,)).fetchone()
        return row[0] if row else None

    def members(self, folder: str) -> list[str]:
        """The folders analysed together with folder: the folder they go into first, then those that go
        into it, by name. A folder without a merge is alone."""
        head = self.merge_target(folder) or folder
        sources = sorted((name for (name,) in self._db.execute(
            "SELECT folder FROM platforms WHERE merge_into = ?", (head,))), key=str.casefold)
        return [head, *sources]

    def place_of(self, directory: Path, path: Path) -> tuple[str, str]:
        """(folder, name) under which the database knows a file of the platform opened as directory: the folder
        of the planned merge it belongs to and its name there, "F/Game.gbc" in a folder of letters (Merkliste
        149). A file no scan has seen: its own folder and name."""
        places = []
        for folder in self.members(self.key(directory)):
            base = folder_path(self.root, folder)
            name = _name_in(base, path)
            if name is not None and self._db.execute(
                    "SELECT 1 FROM files f JOIN platforms p ON p.id = f.platform_id WHERE p.folder = ? AND f.name = ?",
                    (folder, name)).fetchone():
                places.append((len(Path(base).parts), folder, name))
        if places:
            return max(places)[1:]  # the nearest folder
        return self.key(path.parent), path.name

    def golden_name(self, folder: str) -> str | None:
        """The folder's name in the golden copy as planned with F2; None: by its system or its own name."""
        row = self._db.execute("SELECT golden_name FROM platforms WHERE folder = ?", (folder,)).fetchone()
        return row[0] if row else None

    def set_golden_name(self, folder: str, name: str | None) -> None:
        platform_id = self._platform_id(folder, create=name is not None)
        if platform_id is not None:
            with self._db:
                self._db.execute("UPDATE platforms SET golden_name = ? WHERE id = ?", (name, platform_id))

    def golden_names(self) -> dict[str, str]:
        return dict(self._db.execute("SELECT folder, golden_name FROM platforms WHERE golden_name IS NOT NULL"))

    # A platform's own configuration -----------------------------------------------------------

    def own_config(self, folder: str) -> dict | None:
        row = self._db.execute("SELECT config_json FROM platforms WHERE folder = ?", (folder,)).fetchone()
        return json.loads(row[0]) if row and row[0] is not None else None

    def assigned_system(self, folder: str) -> str | None:
        """The system assigned to a platform folder by hand; None: recognized by its name."""
        row = self._db.execute("SELECT system FROM platforms WHERE folder = ?", (folder,)).fetchone()
        return row[0] if row else None

    def assign_system(self, folder: str, system: str | None) -> None:
        """Remembers which system a platform folder holds; None: recognize it by its name again."""
        platform_id = self._platform_id(folder, create=system is not None)
        if platform_id is not None:
            with self._db:
                self._db.execute("UPDATE platforms SET system = ? WHERE id = ?", (system, platform_id))

    def is_no_games(self, folder: str) -> bool:
        row = self._db.execute("SELECT no_games FROM platforms WHERE folder = ?", (folder,)).fetchone()
        return bool(row and row[0])

    def is_omitted(self, folder: str) -> bool:
        """Left out of the golden copy altogether: no games, and not copied whole either (Merkliste 64)."""
        row = self._db.execute("SELECT no_games FROM platforms WHERE folder = ?", (folder,)).fetchone()
        return bool(row and row[0] == 2)

    def set_no_games(self, folder: str, no_games: bool | int) -> None:
        """Marks a folder as holding no games (1, True) or as left out of the golden copy (2); what the
        database knew about it is dropped."""
        platform_id = self._platform_id(folder)
        with self._db:
            if no_games:
                for table in ("files", "manual_moves", "confirmed_saves", "game_info", "media",
                              "gamelist_files"):
                    self._db.execute(f"DELETE FROM {table} WHERE platform_id = ?", (platform_id,))
                self._db.execute("UPDATE platforms SET last_scan = NULL, files = NULL, games = NULL, marked = NULL, "
                                 "removed = NULL, summary_key = NULL WHERE id = ?",
                                 (platform_id,))
            self._db.execute("UPDATE platforms SET no_games = ? WHERE id = ?", (int(no_games), platform_id))

    def set_own_config(self, folder: str, values: dict | None) -> None:
        """Stores the platform's own configuration; None goes back to the default configuration."""
        platform_id = self._platform_id(folder)
        with self._db:
            self._db.execute("UPDATE platforms SET config_json = ?, summary_key = NULL WHERE id = ?",
                             (None if values is None else json.dumps(values, ensure_ascii=False), platform_id))


# A platform of a collection ---------------------------------------------------------------------

SOURCE_MARK = "+"  # a key of a folder of an included collection: "+Paket2|SFC", "+Paket2|sfc/Featured Games"
SOURCE_SEPARATOR = "|"  # never part of a folder's name on Windows, so no such key is ever a real folder
SOURCE_SIGNS = ("/", "\\", SOURCE_SEPARATOR, ":")  # not allowed in the short name of a collection
_sources: dict[str, dict[str, Path]] = {}  # roms folder (as _same_key) -> name -> folder of an included collection


_left_out_twins: dict[str, list[list[str]]] = {}  # roms folder -> twin folders left out of its included collections
_included: dict[str, Path] = {}  # folder of an included collection (as _plain_key) -> the roms folder it is part of


def _plain_key(path: Path) -> str:
    """A path to compare, without asking the drive (resolve can be slow on a network drive)."""
    return os.path.normcase(os.path.abspath(path))


def listed_sources(collection) -> tuple[list[tuple[str, Path]], str]:
    """Collections...: every included collection (with games first, then those only for information) and
    the lines that list them."""
    from translations import tr

    whole, donors = collection.sources(), collection.donors()
    lines = [f"{name}: {folder}" for name, folder in whole]
    lines += [f"{name}: {folder}  ({tr('sources.metadata_label')})" for name, folder in donors]
    return whole + donors, "\n".join(lines) or tr("sources.none")


def _register_sources(root: Path, sources) -> None:
    root_key = _same_key(root)
    for base_key in [key for key, owner in _included.items() if _same_key(owner) == root_key]:
        del _included[base_key]
    _sources[root_key] = {name: Path(path) for name, path in sources}
    for _name, path in sources:
        _included[_plain_key(path)] = Path(root)


def origin_label(folder: Path) -> str:
    """How a file's folder is shown in the game list: its name; one of an included collection as "Paket2: SFC"
    (Merkliste 50), so the origin shows even where both collections call the folder the same."""
    path = os.path.abspath(folder)
    key = os.path.normcase(path)
    for sources in _sources.values():
        for name, base in sources.items():
            base_key = _plain_key(base)
            if key.startswith(base_key + os.sep):
                return f"{name}: {PurePath(path[len(base_key) + 1:]).as_posix()}"
    return Path(folder).name


# "ScreenScraper/12/4518" (a field) or ".../Donor Media/ScreenScraper/12/4518-box-2D-us.png" (a medium)
_SCREENSCRAPER = re.compile(r"(?:^|[/\\])ScreenScraper[/\\](\d+)[/\\](\d+)(?=\D|$)")


def scraped_on(sources, days: dict) -> str | None:
    """When what came from ScreenScraper was fetched, the newest; "" if that is not known, None if nothing did."""
    found = [match.groups() for match in map(_SCREENSCRAPER.search, map(str, sources)) if match]
    return max((days.get(game) or "" for game in found), default=None)


def media_origin(path, root: Path | None = None) -> str | None:
    """Who a medium comes from: "ScreenScraper", the short name of an included collection, or the name of the own
    one (a path below its folder); None if that is not known."""
    text = str(path or "")
    if _SCREENSCRAPER.search(text):
        return "ScreenScraper"
    if os.path.isabs(text):
        return collection_of(Path(text))
    return Path(root).name if root is not None and "/" in text else None


def collection_of(folder: Path) -> str | None:
    """The short name of the included collection a folder belongs to; None for one of the own collection."""
    key = os.path.normcase(os.path.abspath(folder))
    for sources in _sources.values():
        for name, base in sources.items():
            if key.startswith(_plain_key(base) + os.sep):
                return name
    return None


def source_prefix(name: str) -> str:
    return f"{SOURCE_MARK}{name}{SOURCE_SEPARATOR}"


def split_key(key: str) -> tuple[str | None, str]:
    """(collection, folder in it) of a key; collection None for one of the own roms folder."""
    if key.startswith(SOURCE_MARK) and SOURCE_SEPARATOR in key:
        source, folder = key[len(SOURCE_MARK):].split(SOURCE_SEPARATOR, 1)
        return source, folder
    return None, key


def plain_name(key: str) -> str:
    """The folder's own name of a key, without its collection: "+Paket2|SFC" -> "SFC"."""
    return split_key(key)[1]


def shown_key(key: str) -> str:
    """How a key is shown to the user: "+Paket2|SFC" as "Paket2: SFC", an own folder as it is."""
    source, folder = split_key(key)
    return folder if source is None else f"{source}: {folder}"


def source_unreachable(root: Path, key: str) -> bool:
    """The key belongs to an included collection whose folder cannot be reached now (NAS off): what came from
    it stays where it is (Merkliste 50, rule 3)."""
    source = split_key(key)[0]
    if source is None:
        return False
    base = _sources.get(_same_key(root), {}).get(source)
    return base is not None and not base.is_dir()


def folder_path(root: Path, key: str) -> Path:
    """The folder of a key in the database (folder_key's way back): below the roms folder root, or below
    an included collection (Merkliste 50). Every path built from a key goes through here. "shmups [pcengine]":
    the files of the mixed folder shmups that belong to pcengine (Merkliste 68), if there is no folder of
    that name."""
    from workbench_distribute import DistributedFolder, split_distributed

    source, folder = split_key(key)
    distributed = split_distributed(folder)
    if distributed is not None:
        real = folder_path(root, key[:len(key) - len(folder)] + distributed[0])
        if not (real.parent / folder).exists():
            return DistributedFolder(real, platform=distributed[1])
    if source is not None:
        base = _sources.get(_same_key(root), {}).get(source)
        if base is not None:
            return base / folder
    return Path(root) / key  # an unknown collection: a key that is no folder, so nothing is found there


def _name_in(directory: Path, path: Path) -> str | None:
    """A file's name within a platform folder, with "/" in a folder of letters; None if it is not below it."""
    try:
        return path.relative_to(Path(directory)).as_posix()
    except ValueError:
        return None


def _path(directory) -> Path:
    """Path(directory), except for a mixed folder's files of one platform (Merkliste 68): those stay what they
    are, so that their key is theirs and not the real folder's."""
    return directory if getattr(directory, "platform", None) else Path(directory)


def folder_key(root: Path, directory: Path) -> str:
    """A folder's key in the database: its path relative to the roms folder root, with "/"; for a folder of
    an included collection the same with "+<name>|" in front. A mixed folder's files of one platform (Merkliste
    68): the folder's key with " [platform]"."""
    platform = getattr(directory, "platform", None)
    if platform:
        from workbench_distribute import distributed_key

        return distributed_key(folder_key(root, Path(directory)), platform)
    directory = _path(directory)
    try:
        return directory.relative_to(root).as_posix()
    except ValueError:
        pass
    for name, base in _sources.get(_same_key(root), {}).items():
        try:
            return source_prefix(name) + directory.relative_to(base).as_posix()
        except ValueError:
            continue
    return directory.name


def _platform_children(folder: Path) -> list[Path]:
    """The subfolders of a roms folder that are platforms: not hidden, not the database, not gamelist..."""
    try:
        children = list(Path(folder).iterdir())
    except OSError:
        return []
    found = []
    for child in children:
        if not child.is_dir() or child.name == DATABASE_FOLDER or _is_hidden(child):
            continue
        if child.name.casefold().startswith("gamelist"):
            continue
        found.append(child)
    return sorted(found, key=lambda path: path.name.casefold())


def root_of(directory: Path) -> Path | None:
    """The roms folder a platform folder or a collection subfolder (famicom/# PT-BR #) belongs to."""
    directory = _path(directory)
    return collection_root(directory) or collection_root(directory.parent)


def collection_root(directory: Path) -> Path | None:
    """The roms folder of a game repository this platform folder belongs to; None for a folder on its own."""
    parent = Path(directory).parent
    main = _included.get(_plain_key(parent))  # a folder of an included collection: part of the one including it
    if main is not None:
        return main
    return parent if repository_of(parent) is not None else None


def case_twins(folders) -> list[list[str]]:
    """The folders whose names differ only in upper and lower case (mame and MAME), each group sorted.

    Windows does not keep such folders apart on a network drive: it shows the files of one with the size
    or date of the other, so they count as changed after every scan. The program only points this out;
    the collection is not changed."""
    groups: dict[str, list[str]] = {}
    for folder in folders:
        groups.setdefault(folder.casefold(), []).append(folder)
    # lower case first: mame / MAME
    return [sorted(group, key=str.swapcase) for _key, group in sorted(groups.items()) if len(group) > 1]


def twins_text(twins: list[list[str]]) -> str:
    """mame / MAME, fbneo / FBNEO: the groups of case_twins for a message."""
    return ", ".join(" / ".join(group) for group in twins)


CASE_FILES_SHOWN = 8  # files named in the hint; the rest are counted


def case_hint(rows, root: Path | None = None) -> str | None:
    """The overview's hint on folders and files that differ only in case; None if there are none, and
    always outside Windows: there such names are two, and the golden copy gives them names of their own."""
    from translations import tr

    if sys.platform != "win32":
        return None

    parts = []
    folders = case_twins(row.folder for row in rows)
    if root is not None:  # and those left out of its included collections
        folders += _left_out_twins.get(_same_key(root), [])
    if folders:
        parts.append(tr("overview.case_twins", pairs=twins_text(folders)))
    files = [f"{row.folder}: {' / '.join(group)}" for row in rows for group in row.file_twins]
    if files:
        shown = "; ".join(files[:CASE_FILES_SHOWN])
        if len(files) > CASE_FILES_SHOWN:
            shown += " " + tr("overview.case_more", count=len(files) - CASE_FILES_SHOWN)
        parts.append(tr("overview.case_files", files=shown))
    return "\n\n".join(parts) or None


def remember_folder(settings_path: Path, collection: Path | None, directory: Path | None) -> None:
    """On leaving: the game repository in use opens at the next start without a folder. A folder on its
    own is not remembered: it is no longer opened. Never stops the program from closing."""
    from workbench_state import save_last_collection

    folder = start_folder(collection) if collection is not None else None
    if folder is None:
        return
    try:
        save_last_collection(settings_path, folder)
    except OSError:
        pass


def start_folder(folder: Path | None) -> Path | None:
    """The folder a start without a folder opens, and the one remembered: for a roms folder or a platform
    folder of a collection its game repository, so that the program always starts in the overview."""
    if folder is None:
        return None
    folder = Path(folder)
    repository = repository_of(collection_root(folder) or folder)
    return repository.folder if repository is not None else folder


def originals_of(folder: Path) -> Path | None:
    """The roms folder to show for a chosen folder: a game repository opens its collection, a roms
    folder of one itself; None for anything else."""
    repository = read_repository(folder)
    if repository is not None:
        return repository.originals
    return Path(folder) if repository_of(folder) is not None else None


# Raised whenever the rules decide differently, so that the overview counts again (no scan needed).
# 2: save files stay only next to a kept file of their name (2026-11-24).
# 3: a delete keyword leaves "(Japan, USA)" alone when USA is in the priority list (2026-11-24).
# 4: {} counts as a bracket like () and [] (2026-11-24).
# 5: only what may get lost unintentionally is a problem (2026-11-25).
# 6: plain files of the same version with the same content: one stays (2026-11-29).
# 7: files with the same name in the gamelist.xml and an unpacked ROM of the same size are one game, and files a
#    scraper marked as no game go (2026-12-05).
# 8: the program knows the regions' names and short forms, a language lifts a file behind its region, and in
#    ports only the start files are games (2026-12-16).
# 9: a list number with a point goes without a space as well: "003.Title" (2026-12-16).
# 10: files in folders of letters hand over their media and information in the golden copy (2026-12-16).
# 12: a faulty copy [b] loses to every other one, and in a tie the verified copy [!] wins (2026-12-28).
# 13: (World) and (W) count as Japan, USA and Europe, (NP) as Japan (2026-12-28).
# 14: a small ROM beside a ZIP with a ROM of its type is no save file (2026-12-30).
RULES_VERSION = 14


def _packed_end() -> str:
    """How the games of a platform end in the database (workbench_search.pack); an older form is written anew."""
    from workbench_search import PACKED

    return f",{PACKED}]"


def config_key(config: Config) -> str:
    """Fingerprint of the settings that decide, so that the overview knows when to count again."""
    values = {
        "rules": RULES_VERSION,
        # by what they mean: another spelling of a region or another order of the keywords decides the same
        "regions": config.fingerprint(),
        "delete_tags": sorted({" ".join(tag.split()).casefold() for tag in config.delete_tags}),
        "part_tags": sorted({" ".join(tag.split()).casefold() for tag in config.part_tags}), "prefer_zip": config.prefer_zip,
        "prefer_played": config.prefer_played,
    }
    return hashlib.sha256(json.dumps(values, sort_keys=True).encode("utf-8")).hexdigest()[:16]


# How complete a game's metadata are: the weight of each field or kind of medium; together 14 points.
METADATA_WEIGHTS = {
    "description": 3, "image": 3, "rating": 1, "release_date": 1, "developer": 1, "publisher": 1, "genre": 1,
    "players": 1, "video": 1, "boxart": 1,
}
METADATA_TOTAL = sum(METADATA_WEIGHTS.values())
# Media categories (as the gamelist.xml or a folder names them) that count as picture, box art or video.
_METADATA_MEDIA = {
    "image": {"image", "screenshot", "snap", "mix", "miximage", "titleshot", "titlescreen", "title"},
    "boxart": {"boxart", "box", "cover", "3dbox", "thumbnail", "thumb"},
    "video": {"video"},
    "manual": {"manual"},  # only a condition of a profile (Merkliste 75), no points
}


def has_metadata(name: str, fields: dict, categories) -> bool:
    """Whether a ROM has this piece of metadata (a name of METADATA_WEIGHTS, or "manual"): a field with a value (a rating
    above 0) or a medium of its kind."""
    if name in _METADATA_MEDIA:
        return bool(_METADATA_MEDIA[name] & set(categories))
    if name == "rating":
        try:
            return float(fields.get(name) or 0) > 0
        except (TypeError, ValueError):
            return False
    return str(fields.get(name) or "").strip() != ""


def metadata_score(fields: dict, categories) -> int:
    """The points of one ROM: the weights of the fields with a value and of the media it has."""
    categories = set(categories)
    return sum(weight for name, weight in METADATA_WEIGHTS.items() if has_metadata(name, fields, categories))


def holds_game(result, info) -> bool:
    """False for a group of files that are no game: settings, a BIOS, a text (Merkliste 240)."""
    files = (*result.keep, *result.marked)
    return info is None or not files or any(
        (info_of(info, entry.path) or {}).get("kind") != "no_game" for entry in files)


def summary_of(results: list[GroupResult], points=None, info=None) -> tuple[int, int, int, int]:
    """Games, marked files, games of which nothing remains and the metadata points of all games (each game
    counts with its best file; points: rom -> its points), as the overview shows them. info: what is known about
    the files; what holds only files that are no game (settings, a BIOS, a text) is no game (Merkliste 240)."""
    from rom_cleanup_workbench import removes_whole_game

    points = points or {}
    games = [result for result in results if holds_game(result, info)]
    return (len(games), sum(len(result.marked) for result in results),
            sum(1 for result in games if removes_whole_game(result)),
            sum(max((info_of(points, entry.path) or 0 for entry in (*result.keep, *result.marked)), default=0)
                for result in results))


def summary_key(collection: "Collection", folder: str, config: Config) -> str:
    """config_key and the metadata and names of the ROMs: an edit, an import or enriching counts anew."""
    points = "\n".join(f"{rom}\t{score}" for rom, score in sorted(collection.metadata_points(folder).items()))
    names = collection.game_names(folder)
    if names:  # names join games (decide_parts)
        points += "\n#" + "\n".join(f"{rom}\t{name}" for rom, name in sorted(names.items()))
    no_games = collection.scraper_no_games(folder)
    if no_games:  # marked to go (decide_parts)
        points += "\n!" + "\n".join(sorted(no_games))
    others = collection.no_games_of(folder)
    if others:  # not counted (summary_of)
        points += "\n-" + "\n".join(sorted(others))
    moves = collection.moves(folder)
    if moves:  # k and x change what is discarded (Merkliste 241)
        points += "\n=" + "\n".join(f"{name}\t{moves[name]}" for name in sorted(moves))
    from workbench_dat import rule_lines

    listed = rule_lines(collection, folder)
    if listed:  # what No-Intro's lists say about the files, while the rules go by it (P1)
        points += "\n?" + "\n".join(listed)
    return config_key(config) + hashlib.sha256(points.encode("utf-8")).hexdigest()[:8]


def _stamps(directory: Path) -> dict[str, tuple[int | None, int | None]]:
    try:
        return {rom_name(directory, path): (stat.st_size, stat.st_mtime_ns)
                for path, stat in rom_files_with_stat(directory)}
    except OSError:  # a folder that cannot be read counts as changed
        return {}


def quick_scan_facts(directory: Path, old: list[FileFacts], progress=None) -> tuple[list[FileFacts], int]:
    """Reads only new and changed files; unchanged ones (name, size, change time) keep their facts.

    Returns the facts and how many files were read. progress(done, total) counts all files.
    """
    known = {item.name: item for item in old}
    # Size and time from the listing, as the state of the overview has them: on Windows a call by name
    # finds either of two files that differ only in case, and the platform stayed "changed" for ever.
    files = rom_files_with_stat(directory)
    if progress:
        progress(0, len(files))
    facts, read = [], 0
    for done, (path, stat) in enumerate(files, 1):
        stamp = (stat.st_size, stat.st_mtime_ns)
        name = rom_name(directory, path)
        item = known.get(name)
        if item is not None and (item.size, item.mtime_ns) == stamp and stamp != (None, None):
            facts.append(item)
        else:
            facts.append(read_facts(path, stat, name))
            read += 1
        if progress:
            progress(done, len(files))
    return facts, read


def scan_platform(collection: "Collection", directory: Path, progress=None, full: bool = False) -> int:
    """Scans a platform and stores the facts: quickly (only changes) or fully. Returns the files read."""
    name = collection.key(directory)
    old = None if full else collection.load_facts(name)
    if old is None:
        facts = scan_facts(directory, progress)
        read = len(facts)
    else:
        facts, read = quick_scan_facts(directory, old, progress)
    collection.save_facts(name, facts)
    # k and x stay over a scan; a file that changed or is gone forgets its own (_apply_moves, Merkliste 162).
    names = [item.name for item in facts]
    import_gamelist(collection, directory, names, force=full)
    update_media(collection, directory, names)
    return read


def update_media(collection: "Collection", directory: Path, rom_names) -> None:
    """Every ROM gets its row (an empty entry, or "no game" for a BIOS file), then the subfolders are
    searched for media the gamelist.xml does not link."""
    from workbench_gamelist import find_media

    name = collection.key(directory)
    no_games = collection.ensure_entries(name, rom_names)
    games = [rom for rom in rom_names if rom not in no_games]
    known = collection.gamelist_media_paths(name)
    found = find_media(directory, games, known)
    from workbench_gamelist import media_places

    for place in media_places(directory):  # ES-DE's downloaded_media, RetroPie's downloaded_images ...
        more = find_media(directory, games, known, root=place)
        found.assigned += more.assigned
        found.unassigned += more.unassigned
    collection.save_found_media(name, found)


def _gamelist_stamp(directory: Path) -> tuple | None:
    from workbench_gamelist import find_gamelist

    path = find_gamelist(directory)
    try:
        stat = path.stat() if path is not None else None
    except OSError:
        return None
    return None if stat is None else (stat.st_size, stat.st_mtime_ns)


def _source_of(directory: Path, path: Path) -> str | None:
    """None for the platform folder's own gamelist.xml, else the full path (ES-DE, RetroPie)."""
    return None if Path(path).parent == Path(directory) else str(path)


def gamelist_changed(collection: "Collection", directory: Path, stamp=_UNREAD) -> bool:
    """A gamelist.xml that is new or changed since it was read; a deleted one changes nothing.

    stamp: the gamelist's (size, change time) if already read, as the overview does for all platforms at once.
    """
    if stamp is _UNREAD:
        stamp = _gamelist_stamp(directory)
    if stamp is None:
        return False
    record = collection.gamelist_record(collection.key(directory))
    return record is None or (record["size"], record["mtime_ns"]) != stamp


def import_gamelist(collection: "Collection", directory: Path, rom_names, force: bool = False) -> bool:
    """Reads the platform's gamelist.xml if it changed (or force) and takes over what checks out.
    Afterwards information on ROMs and media that are gone is dropped. Returns whether it was read."""
    from workbench_gamelist import find_gamelist, read_gamelist

    directory = _path(directory)
    name = collection.key(directory)
    read = False
    stamp = _gamelist_stamp(directory)
    if stamp is not None and (force or gamelist_changed(collection, directory)):
        path = find_gamelist(directory)  # the platform folder's own, else ES-DE's or RetroPie's
        try:
            sha = hashlib.sha256(path.read_bytes()).hexdigest()
        except OSError:
            sha = None
        record = collection.gamelist_record(name)
        if not force and sha is not None and record is not None and record["sha256"] == sha:
            collection.touch_gamelist(name, stamp)
        else:
            gamelist = read_gamelist(path, directory, rom_names)
            collection.save_gamelist(name, gamelist, stamp, sha, gamelist.media_stamps)
            collection.set_gamelist_source(name, _source_of(directory, path))
            read = True
    collection.forget_missing_info(name, directory, rom_names)
    return read


def gamelist_summary(directory: Path | None) -> str:
    """For the platform line: what the last gamelist.xml brought; empty without one."""
    from translations import tr

    if directory is None:
        return ""
    directory = _path(directory)
    root = collection_root(directory)
    if root is None:
        return ""
    with Collection(root) as collection:
        record = collection.gamelist_record(collection.key(directory))
        assigned, unassigned = collection.media_counts(collection.key(directory))
    parts = []
    if record is not None and record["entries"] is None:
        line = next((item.get("line") for item in record["problems"] if item.get("kind") == "xml_error"), None)
        parts.append(tr("gamelist.unreadable", line=line or "?"))
    elif record is not None:
        parts.append(tr("gamelist.summary", entries=record["entries"], problems=len(record["problems"]),
                        notes=len(record["notes"])))
    if record is not None and record.get("source"):
        parts[-1] += "  " + tr("gamelist.from", path=record["source"])
    if assigned or unassigned:
        parts.append(tr("media.summary", assigned=assigned, unassigned=unassigned))
    return "    ".join(parts)


def open_platform(root: Path, directory: Path, config: Config, progress=None,
                  rescan: bool = False, full: bool = False) -> list[GroupResult]:
    """Decides a platform from the database; scans it first if it was never scanned or rescan is set.

    A rescan is quick (only new and changed files) unless full is set. A folder marked "no games"
    is neither scanned nor opened (ValueError). A planned merge is decided as one platform: the folder
    that receives and those that go into it (opening any of them opens all), duplicates across them.
    """
    root = Path(root)
    name = folder_key(root, directory)
    with Collection(root) as collection:
        if collection.is_no_games(name):
            from translations import tr

            raise ValueError(tr("overview.no_games_locked", platform=name))
        members = [folder for folder in collection.members(name)
                   if folder_path(root, folder).is_dir() and not collection.is_no_games(folder)]
        parts = []
        for folder in members:
            facts = None if rescan else collection.load_facts(folder)
            if facts is None:
                scan_platform(collection, folder_path(root, folder), progress, full=full)
                facts = collection.load_facts(folder)
            parts.append((folder_path(root, folder), facts or []))
        return _decide_members(collection, root, parts, config)


def _decide_members(collection: "Collection", root: Path, parts: list, config: Config) -> list[GroupResult]:
    """decided over the folders of one platform; saves the checksums, what the lists of known games changed and the
    overview's numbers (on the first folder, the one that receives)."""
    from workbench_dat import rule_on, save_effect
    from workbench_search import pack

    folders = [collection.key(directory) for directory, _facts in parts]
    checked = _checked(collection, parts)
    results, changes = _decided(collection, parts, config, checked if rule_on(collection) else {})
    info = members_info(collection, folders)
    for directory, _facts in parts:  # each folder only its own: a same name in the other folder may differ
        collection.update_checksums(collection.key(directory), _digests(directory, results))
    for result in results:  # for the filter and the game view
        for entry in (*result.keep, *result.marked):
            entry.checked = checked.get(file_key(entry.path))
    save_effect(collection, folders, changes)

    def name_of(path) -> tuple | None:
        for directory, _facts in parts:
            name = _name_in(directory, path)
            if name is not None:
                return collection.key(directory), name
        return None

    # after k and x, which count too (Merkliste 241)
    collection.save_summary(folders[0], *summary_of(results, members_points(collection, folders), info),
                            key=members_summary_key(collection, folders, config),
                            found=pack([result for result in results if holds_game(result, info)], info, name_of))
    return results


def _digests(directory: Path, results: list[GroupResult]) -> dict[str, str]:
    """The checksums the decision had to work out for a folder's plain files."""
    return {name: entry._sha256 for result in results for entry in result.keep + result.marked
            if not entry.is_zip and entry._sha256 and (name := _name_in(directory, entry.path)) is not None}


def rule_changes(collection: "Collection", root: Path, folder: str, config: Config) -> list:
    """The games of a platform of which another file stays because of the lists (workbench_dat.RuleChange), from the
    last scan and with the settings as they are, whether the rule is on or off; [] where nothing was checked."""
    folders = [name for name in collection.members(folder)
               if folder_path(root, name).is_dir() and not collection.is_no_games(name)]
    parts = [(folder_path(root, name), collection.load_facts(name) or []) for name in folders]
    if not parts:
        return []
    checked = _checked(collection, parts)
    if not checked:
        return []
    return _decided(collection, parts, with_own_settings(config, collection.own_config(folder)), checked)[1]


def _decided(collection: "Collection", parts: list, config: Config, checked: dict) -> tuple[list[GroupResult], list]:
    """The results over the folders of one platform, and what the lists of known games changed in them: where they
    had a say, everything is decided once more without them. k and x and the favorites are in both, so only a file
    that really goes or stays counts."""
    from workbench_dat import changes_between, listed_as

    listed: dict[Path, dict[str, str]] = {}
    for directory, facts in parts:
        found = ((item.name, checked.get(file_key(directory / item.name))) for item in facts)
        listed[directory] = {name: listed_as(verdict) for name, verdict in found if verdict is not None}
    results = _apply_rules(collection, parts, config, listed)
    if not any(result.by_list for result in results):
        return results, []
    known = {directory: _digests(directory, results) for directory, _facts in parts}  # reads no file twice
    again = [(directory, [replace(item, sha256=item.sha256 or known[directory].get(item.name)) for item in facts])
             for directory, facts in parts]
    return results, changes_between(_apply_rules(collection, again, config, {}), results)


def _checked(collection: "Collection", parts: list) -> dict:
    """What the lists of known games say about each file, by file_key; empty without lists."""
    from workbench_dat import checked_of, has_lists

    if not has_lists(collection):
        return {}
    return {file_key(directory / name): verdict for directory, _facts in parts
            for name, verdict in checked_of(collection, collection.key(directory)).items()}


def _apply_rules(collection: "Collection", parts: list, config: Config, listed: dict) -> list[GroupResult]:
    """The rules, the gamelist's knowledge and the remembered k and x over the folders of one platform."""
    from rom_cleanup_workbench import decide_parts

    from workbench_golden import list_number_width

    folders = [collection.key(directory) for directory, _facts in parts]
    from workbench_enrich import is_arcade_folder

    # A folder numbered through (top100, Handheld nes: 001 ... 500): its list numbers are no part of the names,
    # gaps allowed (Merkliste 92); directory -> the width of its numbers. Never in arcade folders (1942.zip).
    unnumbered = {} if is_arcade_folder(folders[0]) else {
        directory: width for directory, facts in parts
        if (width := list_number_width(item.name for item in facts if "/" not in item.name))}

    titles, not_games = None, set()  # arcade sets of the same name are clones and parents, no regions of one game
    if not is_arcade_folder(folders[0]):
        titles = {}
        for folder in reversed(folders):
            titles.update(collection.game_names(folder))
            not_games |= collection.scraper_no_games(folder)
    order = {name: place for place, (name, _path) in enumerate(collection.sources(), start=1)}
    precedence = {directory: order.get(split_key(folder)[0], 0) for (directory, _facts), folder in zip(parts, folders)}
    labels = {directory: split_key(folder)[0] or directory.name for (directory, _facts), folder in zip(parts, folders)}
    results = decide_parts(parts, config, unnumbered, titles, not_games, precedence, labels, listed)
    info = members_info(collection, folders)
    prefer_known_twin(results, info)
    if is_arcade_folder(folders[0]) and len(folders) > 1:  # arcade gone into mame (Merkliste 44)
        dat = mame_dat(find_mame_dat(collection.root, folders))
        if dat:
            prefer_dat_fit(results, dat)
    apply_played(results, info, config.prefer_played)
    for directory, facts in parts:
        _apply_moves(collection, collection.key(directory), facts, results, config, directory)
    return results


class ByFile(dict):
    """rom -> information over the folders of one platform (the first folder's wins a shared name), and each
    file's own under its path (Merkliste 109): three folders may hold "Berzerk (USA).zip", and the kept one from
    Batocera has a rating the own folder's has not. Look a file up with info_of; values() are every file's."""

    def __init__(self):
        super().__init__()
        self.files: dict[str, object] = {}

    def values(self):
        return list(self.files.values()) if self.files else list(super().values())


def file_key(path) -> str:
    return os.path.normcase(os.path.abspath(str(path)))


def info_of(info: dict, path):
    """What info knows about the file at path: its own entry where info knows files (ByFile), else the entry
    of its name."""
    files = getattr(info, "files", None)
    if files:
        found = files.get(file_key(path))
        if found is not None:
            return found
    return info.get(Path(path).name)


def _by_file(collection: "Collection", folders: list[str], read) -> ByFile:
    result = ByFile()
    for folder in reversed(folders):
        values = read(folder)
        result.update(values)
        directory = folder_path(collection.root, folder)
        for rom, value in values.items():
            result.files[file_key(directory / rom)] = value
    return result


def members_info(collection: "Collection", folders: list[str]) -> dict[str, dict]:
    """rom -> information, over the folders of one platform; each file's own with info_of (ByFile)."""
    return _by_file(collection, folders, collection.game_info)


def members_points(collection: "Collection", folders: list[str]) -> dict[str, int]:
    return _by_file(collection, folders, collection.metadata_points)


def members_summary_key(collection: "Collection", folders: list[str], config: Config) -> str:
    """summary_key over the folders of one platform: another member counts anew."""
    if len(folders) == 1:
        return summary_key(collection, folders[0], config)
    keys = "\n".join(f"{folder}\t{summary_key(collection, folder, config)}" for folder in folders)
    return config_key(config) + hashlib.sha256(keys.encode("utf-8")).hexdigest()[:8]


def _apply_moves(collection: "Collection", name: str, facts: list[FileFacts], results: list[GroupResult],
                 config: Config, directory: Path) -> None:
    """Applies the remembered k and x of the folder name in directory (only to its own files);
    a move of a file that changed since is forgotten."""
    from rom_cleanup_workbench import Review

    moves = collection.moves(name)
    if not moves:
        return
    stamps = {item.name: (item.size, item.mtime_ns) for item in facts}
    review = Review(results, config)
    for result in results:
        for entry in list(result.keep + result.marked):
            rom = _name_in(directory, entry.path)
            if rom not in stamps:
                continue
            move = moves.pop(rom, None)
            if move is None:
                continue
            size, mtime, decision = move
            if stamps[rom] != (size, mtime):
                collection.save_move(name, rom, None, None, None)
            elif decision == "keep" and entry in result.marked:
                review.promote(result, entry)
            elif decision == "kept":  # kept by hand and carried out by a cleanup: stays kept
                if entry in result.marked:
                    review.promote(result, entry)
                    entry.moved = False
                settle_kept_by_hand(entry)
            elif decision == "delete" and entry in result.keep:
                review.demote(result, entry)
    for gone in moves:  # files that are no longer there
        collection.save_move(name, gone, None, None, None)


def record_move(root: Path, directory: Path, entry, kept: bool) -> None:
    """After k or x: remembers the file's new place, or forgets it if it is back where the rules put it."""
    try:
        stat = entry.path.stat()
        size, mtime = stat.st_size, stat.st_mtime_ns
    except OSError:
        size, mtime = None, None
    if entry.moved:
        decision = "keep" if kept else "delete"
    else:  # back where it was: a file kept by hand since a cleanup is kept again
        decision = "kept" if kept and entry.kept_by_hand else None
    with Collection(root) as collection:  # the file's own folder: in a planned merge, not always directory
        collection.save_move(*collection.place_of(directory, entry.path), size, mtime, decision)


def is_played(info: dict | None) -> bool:
    """A favorite, or a game with play time or a play count (gamelist.xml)."""
    return bool(info) and info.get("kind") == "game" and bool(
        info.get("favorite") or (info.get("playtime") or 0) > 0 or (info.get("playcount") or 0) > 0)


def _known_weight(info: dict | None) -> tuple:
    """How much is known about a ROM: favorite, play time, play count, then any game information."""
    if not info or info.get("kind") != "game":
        return (False, 0, 0, False)
    return (bool(info.get("favorite")), info.get("playtime") or 0, info.get("playcount") or 0,
            not info.get("created"))


# Merkliste 44: arcade and mame are one platform. Of two sets of one name from different folders (other MAME
# versions), the one that fits MAME 2003-Plus stays: its ROM files by name and size as in the DAT the collection
# brings (mame/clrmamepro/mame2003/mame2003.dat).
MAME_DAT_NAMES = ("mame2003-plus.dat", "mame2003_plus.dat", "mame2003.dat")
_DAT_FOLDERS = ("clrmamepro", "dat", "dats")
_MAME_DATS: dict = {}  # path -> (mtime, set -> {(rom, size)})


_DAT_PLACES: dict = {}  # (roms folder, platform folders) -> the DAT found there, so that a NAS is asked once


def find_mame_dat(root: Path, folders) -> Path | None:
    """The DAT of MAME 2003-Plus (or 2003) in a folder clrmamepro, dat or dats of the platform's folders."""
    key = (str(root), tuple(folders))
    known = _DAT_PLACES.get(key, ...)
    if known is not ... and (known is None or known.is_file()):
        return known
    _DAT_PLACES[key] = found = _find_mame_dat(root, folders)
    return found


def _find_mame_dat(root: Path, folders) -> Path | None:
    for folder in folders:
        base = folder_path(root, folder)
        try:
            tops = [entry.name for entry in os.scandir(base) if entry.is_dir() and entry.name.casefold() in _DAT_FOLDERS]
        except OSError:
            continue
        for top in tops:
            for current, dirs, files in os.walk(base / top):
                if len(Path(current).relative_to(base).parts) >= 3:
                    dirs[:] = []
                names = {name.casefold(): name for name in files}
                for wanted in MAME_DAT_NAMES:
                    if wanted in names:
                        return Path(current) / names[wanted]
    return None


def mame_dat(path: Path | None) -> dict[str, frozenset]:
    """set name -> its ROM files (name, size) a DAT asks for: none merged from the parent, none without a dump.
    Read with a pattern: the DAT of MAME 2003 is no well-formed XML."""
    if path is None:
        return {}
    try:
        mtime = path.stat().st_mtime_ns
    except OSError:
        return {}
    known = _MAME_DATS.get(str(path))
    if known is not None and known[0] == mtime:
        return known[1]
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {}
    sets = {}
    for game in re.finditer(r'<(?:game|machine) name="([^"]+)"(.*?)</(?:game|machine)>', text, re.S):
        roms = set()
        for rom in re.finditer(r"<rom ([^>]*)/>", game.group(2)):
            values = dict(re.findall(r'(\w+)="([^"]*)"', rom.group(1)))
            if values.get("merge") or values.get("status") == "nodump" or not values.get("size", "").isdigit():
                continue
            roms.add((values.get("name", "").casefold(), int(values["size"])))
        sets[game.group(1).casefold()] = frozenset(roms)
    _MAME_DATS[str(path)] = (mtime, sets)
    return sets


def dat_fit(entry, dat: dict) -> float:
    """How well a set fits the DAT: the share of the ROM files it asks for that the ZIP holds (name and size)."""
    wanted = dat.get(Path(entry.path.name).stem.casefold())
    if not wanted or entry.members is None:
        return 0.0
    have = {(PurePosixPath(member.name).name.casefold(), member.size) for member in entry.members}
    return len(wanted & have) / len(wanted)


def prefer_dat_fit(results: list[GroupResult], dat: dict) -> None:
    """Of two sets of one name from different folders, the one that fits the DAT better stays (Merkliste 44)."""
    from rom_cleanup_workbench import Note, find_problems

    for result in results:
        if len(result.keep) != 1:
            continue
        kept = result.keep[0]
        best, best_fit = kept, dat_fit(kept, dat)
        for other in result.marked:
            if (other.path.name.casefold() == kept.path.name.casefold() and other.path.parent != kept.path.parent
                    and dat_fit(other, dat) > best_fit):
                best, best_fit = other, dat_fit(other, dat)
        if best is kept:
            continue
        result.keep[0] = best
        result.marked[result.marked.index(best)] = kept
        kept.notes = [note for note in best.notes if getattr(note, "kind", None) in ("tie", "warning")]
        kept.notes.append(Note("dat_fit", names=f"{best.path.parent.name}/{best.path.name}"))
        best.notes = [note for note in best.notes if getattr(note, "kind", None) not in ("tie", "warning")]
        result.problems = find_problems(result.keep, result.marked)


def prefer_known_twin(results: list[GroupResult], info: dict[str, dict]) -> None:
    """Of two plain files with the same content, the one with game information or play time stays.

    The rules chose by save file and name; a copy the gamelist knows more about takes the place of a
    kept copy without a save file.
    """
    from rom_cleanup_workbench import Note, find_problems, save_file_stem

    for result in results:
        saves = {save_file_stem(entry.path).casefold() for entry in result.keep
                 if save_file_stem(entry.path) is not None}
        changed = False
        for twin in list(result.marked):
            note = next((note for note in twin.notes if getattr(note, "kind", None) == "identical"
                         and note.values.get("twin")), None)
            keeper = None if note is None else next(
                (entry for entry in result.keep if entry.path.name == note.values.get("names")), None)
            if keeper is None or keeper.path.stem.casefold() in saves:
                continue
            if _known_weight(info.get(twin.path.name)) <= _known_weight(info.get(keeper.path.name)):
                continue
            result.keep[result.keep.index(keeper)] = twin
            result.marked[result.marked.index(twin)] = keeper
            twin.notes.remove(note)
            keeper.notes.append(Note("identical", names=twin.path.name, twin=True))
            for other in result.marked:  # further copies now point to the one that stays
                for index, other_note in enumerate(other.notes):
                    if (other is not keeper and getattr(other_note, "kind", None) == "identical"
                            and other_note.values.get("twin") and other_note.values.get("names") == keeper.path.name):
                        other.notes[index] = Note("identical", names=twin.path.name, twin=True)
            changed = True
        if changed:
            result.problems = find_problems(result.keep, result.marked)


def apply_played(results: list[GroupResult], info: dict[str, dict], prefer: bool) -> None:
    """The setting "favorites and played games" after the rules have decided.

    Always: a file to delete that is a favorite or was played gets a note. With prefer: within a
    game, the favorite (else the file played longest, else most often) is kept; if the rules kept
    a single other file, that one gives way. Save files follow the kept file of their name.
    """
    from rom_cleanup_workbench import Note, _has_note, find_problems, save_file_stem

    for result in results:
        if prefer:
            candidates = [entry for entry in result.keep + result.marked
                          if is_played(info.get(entry.path.name)) and save_file_stem(entry.path) is None]
            if candidates:
                best = max(candidates, key=lambda entry: (bool(info[entry.path.name].get("favorite")),
                                                          info[entry.path.name].get("playtime") or 0,
                                                          info[entry.path.name].get("playcount") or 0))
                if best in result.marked:
                    result.marked.remove(best)
                    roms = [entry for entry in result.keep if save_file_stem(entry.path) is None]
                    if len(roms) == 1:
                        gone = roms[0]
                        result.keep.remove(gone)
                        gone.notes.append(Note("replaced_by_played", name=best.path.name))
                        result.marked.insert(0, gone)
                        for save in [entry for entry in result.keep if save_file_stem(entry.path) is not None
                                     and save_file_stem(entry.path).casefold() == gone.path.stem.casefold()]:
                            result.keep.remove(save)
                            save.notes.append(Note("save_orphan", name=save_file_stem(save.path)))
                            result.marked.append(save)
                    best.notes.append(Note("kept_played"))
                    result.keep.insert(0, best)
                    for save in [entry for entry in result.marked if _has_note(entry.notes, "save_orphan")
                                 and (save_file_stem(entry.path) or "").casefold() == best.path.stem.casefold()]:
                        result.marked.remove(save)
                        save.notes[:] = [note for note in save.notes if getattr(note, "kind", None) != "save_orphan"]
                        result.keep.append(save)
                    result.problems = find_problems(result.keep, result.marked)
        for entry in result.marked:
            if is_played(info.get(entry.path.name)) and not _has_note(entry.notes, "played_marked"):
                entry.notes.append(Note("played_marked"))


# The overview ----------------------------------------------------------------------------------

# Files a roms folder may hold besides its platform folders: notes, pictures, documents.
SIDE_FILE_EXTENSIONS = frozenset({
    ".txt", ".nfo", ".diz", ".md", ".pdf", ".rtf", ".doc", ".docx", ".htm", ".html", ".url", ".log",
    ".ini", ".xml", ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp",
})
# In a platform folder .md is a Mega Drive ROM (Golden Axe (USA).md), not a text: it counts as a game there.
PLATFORM_SIDE_EXTENSIONS = SIDE_FILE_EXTENSIONS - {".md"}


def is_document(name: str) -> bool:
    """A text, picture or web page among the games (_missing.txt): the golden copy leaves it out, so it is no
    game (Merkliste 240)."""
    return Path(name).suffix.casefold() in PLATFORM_SIDE_EXTENSIONS


def is_collection(folder: Path) -> bool:
    """A roms folder: it has a game repository or an old database, or it holds no ROM files itself
    (side files such as info.txt do not count) but platform folders."""
    folder = Path(folder)
    if repository_of(folder) is not None or old_database(folder) is not None:
        return True
    if is_repository(folder) or other_system(folder) is not None:
        return False  # the game repository around a collection is none itself
    try:
        if any(path.suffix.casefold() not in SIDE_FILE_EXTENSIONS for path in rom_files(folder)):
            return False
    except OSError:
        return False
    return any(child.is_dir() and not _is_hidden(child) for child in folder.iterdir())


@dataclass
class OverviewRow:
    """One line of the overview: a platform folder and what the database knows about it."""

    folder: str
    state: str
    files: int | None = None
    games: int | None = None
    marked: int | None = None
    last_scan: str | None = None
    has_own_config: bool = False
    has_games: bool = True  # False: not a single game file in the folder (side files do not count)
    info: int | None = None  # ROMs of the list with information from the gamelist.xml
    gamelist_problems: int | None = None  # what the last gamelist.xml import did not take over; None: none read
    removed: int | None = None  # games of which nothing remains
    info_points: int | None = None  # the metadata points of all games together
    system: str | None = None  # the system the folder holds (standard name); None: not known
    system_by_hand: bool = False  # assigned by hand rather than recognized by the folder's name
    golden: str | None = None  # its golden copy: missing, current or outdated (workbench_golden); None: no games
    merged_into: str | None = None  # planned (j, v): the folder it goes into; its games are counted there
    parent: str | None = None  # a collection subfolder (famicom/# PT-BR #): the platform folder it lies in
    parent_merged: bool = False  # a subfolder whose platform goes into another (sfc/Featured Games under snes)
    sources: list = field(default_factory=list)  # planned: the folders that go into this one
    file_twins: list = field(default_factory=list)  # files differing only in case (QIX.zip, Qix.zip)
    golden_name: str | None = None  # planned (F2): its name in the golden copy
    unassignable: bool = False  # a subfolder of a folder of no system whose files fit no platform (Merkliste 91)
    own_files: int | None = None  # with folders going into it: the files of its own folder alone (Merkliste 107)
    own_state: str | None = None  # with folders going into it: the state of its own folder alone
    verified_games: tuple[int, int] | None = None  # (verified by No-Intro's lists, all); None: nothing checked

    @property
    def holds_games(self) -> bool:
        """Games of its own, or only those of the folders that go into it (pcengine, empty, with tg16; Merkliste
        216): it is a platform all the same, with a golden copy that has a state."""
        return self.has_games or bool(self.sources and self.files)

    @property
    def can_be_named(self) -> bool:
        """Whether a name planned with F2 counts (Merkliste 267): only for a platform folder without a known
        system that gets a folder of its own in the golden copy; a name planned before can always be taken back."""
        if self.system is not None or self.parent is not None:
            return False
        return self.golden_name is not None or (
            self.merged_into is None and self.state != "omitted" and self.holds_games)

    @property
    def shown_system(self) -> str | None:
        """The system to show after the folder's name: only where it differs from that name."""
        if self.system is None or self.system == plain_name(self.folder).strip().casefold():
            return None
        return self.system

    @property
    def complete(self) -> int | None:
        """Metadata complete: the points of all games of the points they could have, in percent (rounded
        down, 100 only if every game has everything)."""
        return percent(self.info_points, None if self.games is None else self.games * METADATA_TOTAL)

    @property
    def verified(self) -> int | None:
        """The games of which a file that stays is in No-Intro's list, in percent; None: nothing checked."""
        return percent(*self.verified_games) if self.verified_games else None


def percent(part: int | None, whole: int | None) -> int | None:
    """part of whole in percent, rounded down (100 only if all); None without a whole."""
    if part is None or not whole:
        return None
    return part * 100 // whole


def overview_totals(rows, columns) -> list:
    """The overview's total line: sums; for complete the share of all games with information, for verified that of
    the platforms with a check."""
    totals = []
    for column in columns:
        if column == "complete":
            counted = [row for row in rows if row.info_points is not None and row.games]
            totals.append(percent(sum(row.info_points for row in counted),
                                  sum(row.games for row in counted) * METADATA_TOTAL))
        elif column == "verified":
            counted = [row.verified_games for row in rows if getattr(row, "verified_games", None)]
            totals.append(percent(sum(good for good, _all in counted), sum(every for _good, every in counted)))
        else:
            totals.append(sum(getattr(row, column) or 0 for row in rows))
    return totals


def overview(root: Path, config: Config) -> list[OverviewRow]:
    """The platforms of a collection; numbers computed with other settings are computed again (no scan).
    What the database knows about folders that are gone is dropped first."""
    from concurrent.futures import ThreadPoolExecutor

    with Collection(root) as collection:
        collection.forget_missing()
        folders = collection.platform_folders()
        # The folder listings wait on the disk or the network, not on Python: read them side by side.
        # On a NAS with 170 platforms one after the other took over 5 s, and the window froze meanwhile.
        with ThreadPoolExecutor(max_workers=8) as pool:
            stamps = list(pool.map(lambda directory: (_stamps(directory), _gamelist_stamp(directory)), folders))
        keys = [collection.key(directory) for directory in folders]
        family = families(keys)
        join_systems(collection, folders, family, [has_game_files(stamp[0]) for stamp in stamps])
        join_distributed(collection, folders, family)
        # Every folder is listed once, side by side; the rows share the listings (a platform's row also
        # needs those of the folders that go into it). Listing them again cost seconds on a NAS.
        listings = {key: stamp[0] for key, stamp in zip(keys, stamps)}
        no_games = {key for key in keys if collection.is_no_games(key)}
        with ThreadPoolExecutor(max_workers=8) as pool:
            found = list(pool.map(lambda pair: [] if pair[0] in no_games
                                  else collection_subfolders(pair[1]), zip(keys, folders)))
        subfolders = [(key, directory / name)
                      for key, directory, names in zip(keys, folders, found) for name in names]
        for key, subfolder in subfolders:
            _join_subfolder(collection, subfolder, key)  # before the rows: they count it
        with ThreadPoolExecutor(max_workers=8) as pool:
            for (_directory, subfolder), listing in zip(subfolders, pool.map(
                    lambda pair: _stamps(pair[1]), subfolders)):
                listings[collection.key(subfolder)] = listing
        rows = [_overview_row(collection, directory, config, *stamp, family=family, listings=listings)
                for directory, stamp in zip(folders, stamps)]
        by_folder = {row.folder: row for row in rows}
        for key, subfolder in subfolders:
            rows.append(_subfolder_row(collection, subfolder, by_folder[key], config, listings))
        for row in rows:
            row.file_twins = case_twins(listings.get(row.folder) or {})
        return rows


def refresh_rows(root: Path, config: Config, rows: list[OverviewRow], directory: Path) -> list[OverviewRow]:
    """Back from a platform into the overview (Merkliste 61): only the rows of that platform, of the folders
    analysed with it and of its subfolders are computed again; the others are taken as they were. The whole
    overview lists every folder on the drive and took 19 s on a NAS with 390 folders."""
    with Collection(root) as collection:
        key = collection.key(_path(directory))
        target = collection.merge_target(key) or key
        members = {target, key, *collection.members(target)}
        family = families([row.folder for row in rows if not row.parent])
        fresh: dict[str, OverviewRow] = {}
        for row in rows:
            if row.folder in members and not row.parent and folder_path(root, row.folder).is_dir():
                listing = _stamps(folder_path(root, row.folder))
                fresh[row.folder] = _overview_row(collection, folder_path(root, row.folder), config, listing,
                                                  family=family)
                fresh[row.folder].file_twins = case_twins(listing)
        parents = {row.folder: fresh.get(row.folder, row) for row in rows if not row.parent}
        for row in rows:
            if row.parent and (row.parent in members or row.folder in members) and row.parent in parents \
                    and folder_path(root, row.folder).is_dir():
                fresh[row.folder] = _subfolder_row(collection, folder_path(root, row.folder), parents[row.parent],
                                                   config)
    return [fresh.get(row.folder, row) for row in rows]


def _join_subfolder(collection: "Collection", directory: Path, platform: str) -> None:
    """A subfolder named like its platform (mame/MAME, gb/GB, left over from moving one folder into the other)
    is no collection of its own: it goes into its platform by itself, unless j took it out. Every other
    collection subfolder (gb/Featured Games, snes/HACKS) stays out until j integrates it: that is the user's
    decision, folder by folder."""
    key = collection.key(directory)
    if collection.merge_target(key) or collection.is_apart(key):
        return
    if (directory.name.casefold() != Path(plain_name(platform)).name.casefold()
            and not (directory.name.casefold() in EMULATOR_SUBFOLDERS and holds_roms(_stamps(directory)))):
        return
    collection.plan_merge(key, collection.merge_target(platform) or platform)


# Subfolders named after an emulator (neogeo/fba, mame/fbneo): ROMs in them go in by themselves, but often they
# hold only the emulator's save states and NVRAM, and then they stay out (Merkliste 58).
EMULATOR_SUBFOLDERS = {"fba", "fbneo", "fbalpha", "finalburn", "finalburnneo", "mame2000", "mame2003",
                       "mame2003-plus", "mame2010", "mame2015", "mame2016", "advmame", "mame4all"}
EMULATOR_STATE_EXTENSIONS = {".fs", ".nv", ".nvram", ".state", ".hi", ".cfg", ".ini", ".opt"}  # FBNeo, MAME


def holds_roms(listing) -> bool:
    """A game file that is no save state, NVRAM or setting (aburner.fs, cps2 .nv files are none)."""
    from rom_cleanup_workbench import SAVE_FILE_EXTENSIONS, save_file_stem

    return any(Path(name).suffix.casefold() not in EMULATOR_STATE_EXTENSIONS | SAVE_FILE_EXTENSIONS
               and save_file_stem(Path(name)) is None and game_file_count([name]) for name in listing)


def join_systems(collection: "Collection", folders, family: str, has_games=None) -> list[tuple[str, str]]:
    """Folders whose system has one standard name are one platform by themselves (ATOMISWAVE and atomiswave,
    sms and mastersystem): they are planned into the folder that has the standard name, else the first by
    name. The folder with the standard name receives them even without games of its own (pcenginecd with
    only a gamelist.xml). Folders kept apart (j took their merge back), merged by hand elsewhere, other
    folders without games, of no known system or with a name of their own (F2) stay as they are. Returns the
    merges planned now."""
    from workbench_platforms import BATOCERA, system_of, target_name

    groups: dict[str, list[str]] = {}
    empty: set[str] = set()  # folders without games: they only receive, and only under the standard name
    for number, directory in enumerate(folders):
        name = collection.key(directory)
        games = has_games[number] if has_games is not None else has_game_files(_stamps(directory))
        if collection.is_no_games(name) or collection.golden_name(name):
            continue
        system = collection.assigned_system(name) or system_of(plain_name(name), family_for(family, name))
        if system is None:
            continue
        standard = (target_name(system, BATOCERA) or system).casefold()
        if not games:
            if name != plain_name(name) or name.casefold() != standard:
                continue  # tg16cd with only a gamelist.xml: nothing to give, and not the folder that receives
            empty.add(name)
        groups.setdefault(standard, []).append(name)
    planned = []
    for standard, names in groups.items():
        # pcenginecd with only a gamelist.xml still receives PCECD: the overview then shows it as the others
        if len(names) < 2 or all(name in empty for name in names):
            continue
        names = [name for name in names if not collection.is_apart(name)]
        # the own folder of the standard name first, then the own folders, then those of included collections
        names.sort(key=lambda name: (name.casefold() != standard, name != standard, name != plain_name(name),
                                     name.casefold()))
        heads = [name for name in names if not collection.merge_target(name)]
        if not heads:
            continue
        head = heads[0]
        for name in names:
            if name == head or collection.merge_target(name):
                continue  # the folder that receives, or one merged by hand already
            collection.plan_merge(name, head)
            planned.append((name, head))
    return planned


def join_distributed(collection: "Collection", folders, family: str) -> list[tuple[str, str]]:
    """A mixed folder's files of one platform (Merkliste 68) go into the folder of that platform by themselves,
    the own one first; where the golden copy has none, they become that platform's folder (its name planned as
    with F2). Unless j took the merge back. Returns the merges planned now."""
    from workbench_platforms import BATOCERA, system_of, target_name

    names = {}
    for directory in folders:
        if getattr(directory, "platform", None):
            continue
        key = collection.key(directory)
        if collection.is_no_games(key):
            continue
        system = collection.assigned_system(key) or system_of(plain_name(key), family_for(family, key))
        target = collection.golden_name(key) or (target_name(system, BATOCERA) or system if system
                                                 else plain_name(key))
        names.setdefault(target.casefold(), []).append(key)
    planned = []
    for directory in folders:
        platform = getattr(directory, "platform", None)
        if not platform:
            continue
        key = collection.key(directory)
        if collection.merge_target(key) or collection.is_apart(key) or collection.golden_name(key):
            continue
        candidates = sorted(names.get(platform.casefold(), []),
                            key=lambda name: (name != plain_name(name), name.casefold() != platform, name.casefold()))
        if not candidates:
            collection.set_golden_name(key, platform)  # no folder of that platform yet: this one becomes it
            continue
        head = collection.merge_target(candidates[0]) or candidates[0]
        collection.plan_merge(key, head)
        planned.append((key, head))
    return planned


# Files of an installed game (DOS, ScummVM) or of an emulator, not ROMs: a subfolder with them is a game folder.
PROGRAM_EXTENSIONS = frozenset({
    ".exe", ".com", ".bat", ".cmd", ".dll", ".dat", ".cfg", ".conf", ".ovl", ".drv", ".sys", ".cnf", ".pc",
    ".sh", ".py", ".lua", ".json", ".db", ".so",
    # what an emulator writes next to the games: high scores, NVRAM, save states, recorded input
    ".hi", ".hs", ".nv", ".nvram", ".state", ".sta", ".inp", ".cht",
})
# Folders an emulator or frontend keeps beside the games: never a collection of games of their own.
EMULATOR_FOLDERS = frozenset({
    "hi", "hiscore", "nvram", "cfg", "config", "saves", "save", "savestates", "states", "sta", "snap", "snaps",
    "inp", "memcard", "diff", "cheats", "cheat", "logs", "backup", "backups",
})


def daphne_folder(directory: Path) -> bool:
    """A folder of laserdisc games for Daphne/Hypseus (Merkliste 90): a game is a folder ace.daphne (.dat, .m2v,
    .ogg, .txt) with its ROM in roms/ace.zip beside it, and the gamelist.xml names the .daphne folders. Such a
    folder goes into the golden copy as it is, roms/ and its media folders included."""
    try:
        with os.scandir(_path(directory)) as entries:
            return any(entry.name.casefold().endswith(".daphne") and entry.is_dir() for entry in entries)
    except OSError:
        return False


def collection_subfolders(directory: Path) -> list[str]:
    """The subfolders of a platform folder that hold a collection of games of their own (famicom/# PT-BR #,
    famicom/top100, gb/Featured Games): not hidden, no media folder, no game folder (Game.pc, a multi-disc
    game, an installed game with program files), at least two games, and ROMs only: no program or save files.
    A folder sorted by initial (A to Z) counts with the files of its letters. The kinds of the platform's own
    files do not matter: gb may hold ZIPs and its "Featured Games" plain .gb files."""
    from rom_cleanup_workbench import (
        _HIDDEN_ATTRIBUTE, _INDEX_FOLDER_RE, _NO_ROM_PREFIX, SAVE_FILE_EXTENSIONS, game_key, parse_filename, rom_files,
    )
    from workbench_export import _MEDIA_FOLDERS
    from workbench_gamelist import category_of

    if getattr(directory, "platform", None):
        return []  # a mixed folder's files of one platform (Merkliste 68): no subfolders of its own
    directory = _path(directory)
    from workbench_ports import ports_folder

    if ports_folder(directory):
        return []  # its folders hold the data of its start files (Merkliste 144)
    # One reading of the folder: on Windows its listing already says what is a folder and what is hidden.
    # A call per entry took 20 s for the overview of a collection on a NAS (mame alone has very many files).
    own, names = set(), []
    try:
        with os.scandir(directory) as entries:
            for entry in entries:
                name = entry.name
                if name.startswith("."):
                    continue
                try:
                    is_dir = entry.is_dir()
                    hidden = getattr(entry.stat(), "st_file_attributes", 0) & _HIDDEN_ATTRIBUTE
                except OSError:
                    continue
                if hidden:
                    continue
                if is_dir:
                    names.append(name)
                elif not name.casefold().startswith(_NO_ROM_PREFIX):
                    own.add(Path(name).suffix.casefold())
    except OSError:
        return []
    own -= PLATFORM_SIDE_EXTENSIONS
    if any(name.casefold().endswith(".daphne") for name in names):
        names = [name for name in names if name.casefold() != "roms"]  # the ROMs of the .daphne games (90)
    kinds = own | {".zip", ".7z"}
    found = []
    for name in sorted(names, key=str.casefold):
        child = directory / name
        if (category_of(name) or name.casefold() in _MEDIA_FOLDERS or Path(name).suffix
                or name.casefold() in EMULATOR_FOLDERS or name.casefold().startswith("logs")
                or _INDEX_FOLDER_RE.match(name)):
            continue  # a letter (A ... Z) is part of the folder sorted by initial, no collection of its own
        try:
            files = [path for path in rom_files(child) if path.suffix.casefold() not in PLATFORM_SIDE_EXTENSIONS]
        except OSError:
            continue
        # Settings of an emulator (sfc.cfg, smc.cfg) are no program files: they do not make a game folder of it
        # (sfc/Featured Games, Merkliste 41). Program files (DOS: .exe) and what an emulator writes beside
        # its games (fbneo/1944.nv: another emulator's set) still do.
        # Save games beside the ROMs (gbc/Featured Games: Pokemon .srm and .rtc, nes/HACKS: one .srm) do not
        # make a game folder of it either: they never go into an export (Merkliste 82, 86).
        files = [path for path in files
                 if path.suffix.casefold() != ".cfg" and path.suffix.casefold() not in SAVE_FILE_EXTENSIONS]
        if len(files) < 2 or any(path.suffix.casefold() not in kinds and (
                path.suffix.casefold() in PROGRAM_EXTENSIONS or not path.suffix) for path in files):
            continue
        if len({game_key(parse_filename(path.name)[0]) for path in files}) < 2:
            continue  # one game in several files: a game folder
        found.append(name)
    return found


def _subfolder_row(collection: "Collection", directory: Path, parent: OverviewRow, config: Config,
                   listings: dict | None = None) -> OverviewRow:
    """The row of a collection subfolder: integrated (it goes into its platform, its games counted there) or
    not (left out of the golden copy)."""
    key = collection.key(directory)
    target = collection.merge_target(key)
    stamps = (listings or {}).get(key)
    if stamps is None:
        stamps = _stamps(directory)
    state = collection.state(directory, stamps)
    row = collection.platform(key)
    # Not integrated: not scanned, but its game files counted from the listing, so that one sees what it
    # holds before j (Merkliste 57: a folder sfc/GAMES full of files looked empty).
    files = row.files if target else game_file_count(stamps)
    unassignable = False
    if target is None and parent.system is None:
        # pacman in collections: arcade sets only, which j would put into a folder no export takes, and spreading
        # leaves out; left out and locked, its files in the list of what is not spread (Merkliste 91)
        from workbench_distribute import note_unassignable, unassignable_folder

        unassignable = unassignable_folder(directory)
        note_unassignable(collection, key, unassignable)
        if unassignable:
            state = OMITTED
    if target is None and state != OMITTED:
        state = NOT_SCANNED  # also one taken out again: its old scan does not count, and no date is shown
    return OverviewRow(key, state, files, last_scan=row.last_scan if target else None,
                       has_games=True, merged_into=target, parent=parent.folder,
                       parent_merged=bool(parent.merged_into), unassignable=unassignable)


def subfolder_contents(root: Path, key: str, limit: int = 60) -> str:
    """Enter on a collection subfolder that is not integrated (Merkliste 55): what it holds, without
    integrating or scanning it. Its game files by name; a check mark where the platform it would go into has a
    file of that name already (# MK # in Handheld mame: all three)."""
    from translations import tr
    from workbench_names import folder_details, game_notes, numbered, shared_notes
    from workbench_state import format_kb, format_mb

    with Collection(root) as collection:
        parent = key.rsplit("/", 1)[0]
        target = collection.merge_target(parent) or parent
        members = [member for member in collection.members(target) if member != key]
    stamps = _stamps(folder_path(root, key))
    names = sorted((name for name in stamps if game_file_count([name])), key=str.casefold)
    there = {Path(name).name.casefold() for member in members if folder_path(root, member).is_dir()
             for name in _stamps(folder_path(root, member))}
    known = sum(Path(name).name.casefold() in there for name in names)
    # Above the list what is known about the folder and what nearly all its games have in common; beside each
    # game its size and what else the brackets of its name say (Merkliste 266).
    notes = {name: game_notes(key, Path(name).name) for name in names}
    shared = shared_notes(list(notes.values()))
    head = [tr("subfolder.contents", folder=shown_key(key), count=len(names), known=known, platform=shown_key(target))]
    if details := folder_details(key):
        head.append(details)
    head += [tr("subfolder.shared", count=count, total=len(names), note=note) for note, count in shared]
    if numbered([Path(name).name for name in names]):
        head.append(tr("subfolder.numbered"))
    if names:
        head.append(tr("subfolder.size", size=format_mb(sum(stamps[name][0] or 0 for name in names))))
    common = {note for note, _count in shared}
    width = min(max((len(name) for name in names[:limit]), default=0), 60)
    lines = []
    for name in names[:limit]:
        mark = "✓" if Path(name).name.casefold() in there else "  "
        own = " · ".join(note for note in notes[name] if note not in common)
        lines.append(f"{mark} {name:<{width}}  {format_kb(stamps[name][0]):>10}  {own}".rstrip())
    if len(names) > limit:
        lines.append(tr("enrich.more", count=len(names) - limit))
    return "\n".join(head) + "\n\n" + "\n".join(lines)


def integrate_subfolder(root: Path, key: str, progress=None) -> str | None:
    """j on a collection subfolder: it goes into its platform (and on with it where that goes) and is scanned
    at once, or, if it did already, it is left out again. Returns the folder it now goes into, None if it is
    left out. progress(done, total) counts the files of the scan."""
    with Collection(root) as collection:
        if collection.merge_target(key):
            collection.plan_merge(key, None)
            collection.set_apart(key, True)  # stays out, also where it would go in by itself
            return None
        parent = key.rsplit("/", 1)[0]
        target = collection.merge_target(parent) or parent
        collection.plan_merge(key, target)
        if collection.platform(key).last_scan is None:
            scan_platform(collection, folder_path(root, key), progress)
        return target


COLUMN_CHARACTERS = 10  # what a column of the overview has room for; only the last scan needs more
# A heading that sorts is one shorter: the arrow stands behind it.
_SHORT = frozenset({"marked", "complete", "golden", "golden.outdated", "state.not_scanned", "state.no_games",
                    "state.omitted"})


def column_text(name: str) -> str:
    """A heading or a state of the overview's table, short enough for its column (Merkliste 233)."""
    from translations import tr

    return tr(f"overview.short.{name}" if name in _SHORT else f"overview.{name}")


def golden_text(row) -> str:
    """The column Golden Copy."""
    return column_text(f"golden.{row.golden}") if getattr(row, "golden", None) else ""


def state_text(row) -> str:
    """The column State. A subfolder not integrated says so behind its name and was never scanned: a line there, so
    that "not scanned" does not make the column wide and the gap before the next one large (Merkliste 233)."""
    if getattr(row, "parent", None) and not getattr(row, "merged_into", None) and row.state == NOT_SCANNED:
        return "–"
    return column_text(f"state.{row.state}")


def can_be_integrated(row) -> bool:
    """A collection subfolder that is not integrated and that j can put into its platform."""
    return bool(row.parent and not row.merged_into and not row.unassignable)


def integrate_subfolders(root: Path, keys, progress=None) -> tuple[list[str], list[tuple[str, str]]]:
    """j on several collection subfolders chosen together (Merkliste 272): each goes into its platform; one that
    is integrated already stays so. Returns those integrated and (folder, error) of those that could not be;
    one that fails does not keep the others out. progress(folder, done, total) counts the files of a scan."""
    done, failed = [], []
    for key in keys:
        with Collection(root) as collection:
            if collection.merge_target(key):
                continue
        try:
            integrate_subfolder(root, key, (lambda ready, total, key=key: progress(key, ready, total))
                                if progress else None)
            done.append(key)
        except Exception as error:  # a folder that is gone, a share that went away
            failed.append((key, str(error)))
    return done, failed


def family_of(names) -> str:
    from workbench_platforms import family_of as family

    return family(names)


def families(keys) -> dict[str | None, str]:
    """The family of the folder names (see family_of) of each collection: the own (None) and every included
    one, each by its own folders (one may use the stock names SFC, FC, the other sfc, nes)."""
    names: dict[str | None, list[str]] = {}
    for key in keys:
        source, folder = split_key(key)
        names.setdefault(source, []).append(folder)
    return {source: family_of(found) for source, found in names.items()}


def family_for(family, key: str) -> str | None:
    """The family a folder's name is read in: family is one for all, or one per collection (families)."""
    if isinstance(family, dict):
        return family.get(split_key(key)[0]) or family.get(None)
    return family


def _set_system(collection: "Collection", row: OverviewRow, family: str | None) -> OverviewRow:
    """Gives the row the system its folder holds: as assigned by hand, else recognized by its name within
    the family of the collection (stock firmware or EmulationStation). Folders without games have none."""
    from workbench_platforms import system_of

    if row.has_games:
        assigned = collection.assigned_system(row.folder)
        if family is None:
            family = families(collection.key(directory) for directory in collection.platform_folders())
        row.system_by_hand = assigned is not None
        row.system = assigned or system_of(plain_name(row.folder), family_for(family, row.folder))
    return row


def _overview_row(collection: "Collection", directory: Path, config: Config, stamps: dict | None = None,
                  gamelist_stamp=_UNREAD, family: str | None = None, listings: dict | None = None) -> OverviewRow:
    """One platform's row; numbers computed with other settings are computed again (no scan). family: that
    of the collection's folder names (see workbench_platforms.family_of), found out if not given."""
    row = _set_system(collection, _numbers_row(collection, directory, config, stamps, gamelist_stamp, listings),
                      family)
    row.golden_name = collection.golden_name(row.folder)
    row.golden = golden_state(collection, row, config)
    if row.golden == "current" and _waits_for_donor(collection, row):
        row.golden = "outdated"
    if row.games and not row.merged_into:
        from workbench_dat import verified_games

        row.verified_games = verified_games(collection, [row.folder, *row.sources])
    return row


def _waits_for_donor(collection: "Collection", row: OverviewRow) -> bool:
    """Whether the next F12 looks for information and media for this platform in a collection just included for them
    (Merkliste 307). Only what is shown: golden_state stays as it is, so F12 compares no more files for it."""
    from workbench_enrich import waiting_platforms

    if collection.waiting is None:  # once for all rows
        collection.waiting = waiting_platforms(collection)
    return not collection.waiting.isdisjoint((row.folder, *row.sources))


def golden_state(collection: "Collection", row: OverviewRow, config: Config) -> str | None:
    """Whether a scanned platform's golden copy is missing, current or outdated; None for the others."""
    from workbench_golden import GOLDEN_CURRENT, GOLDEN_MISSING, GOLDEN_OUTDATED

    if row.state != CURRENT or not row.holds_games or getattr(row, "merged_into", None):
        return None
    key = collection.golden_keys().get(row.folder)
    if key is None:
        return GOLDEN_MISSING
    effective = with_own_settings(config, collection.own_config(row.folder))
    return GOLDEN_CURRENT if key == collection.members_golden_key(row.folder, effective) else GOLDEN_OUTDATED


def _numbers_row(collection: "Collection", directory: Path, config: Config, stamps: dict | None,
                 gamelist_stamp, listings: dict | None = None) -> OverviewRow:
    """The numbers of a platform. A folder that goes into another (planned merge) has only its files and
    its state: its games are counted with the folder that receives it, which shows the whole platform
    and the worst state of its folders."""
    name = collection.key(directory)
    if collection.is_no_games(name):
        return OverviewRow(name, OMITTED if collection.is_omitted(name) else NO_GAMES,
                           has_own_config=collection.own_config(name) is not None, has_games=False)
    if stamps is None:
        stamps = _stamps(directory)
    state = collection.state(directory, stamps, gamelist_stamp)
    row = collection.platform(name)
    target = collection.merge_target(name)
    if target is not None and folder_path(collection.root, target).is_dir():
        return OverviewRow(name, state, row.files, last_scan=row.last_scan, has_own_config=row.has_own_config,
                           has_games=has_game_files(stamps), merged_into=target)
    root = collection.root
    folders = [folder for folder in collection.members(name)
               if folder_path(root, folder).is_dir() and not collection.is_no_games(folder)]
    listings = listings or {}
    own_state = state
    states = [state] + [collection.state(folder_path(root, folder), listings.get(folder)) for folder in folders[1:]]
    for worst in (NOT_SCANNED, CHANGED):
        if worst in states:
            state = worst
            break
    effective = with_own_settings(config, collection.own_config(name))
    key = members_summary_key(collection, folders, effective)
    if state != NOT_SCANNED and (row.summary_key != key or not collection.knows_games(name, key)):
        _decide_members(collection, root, [(folder_path(root, folder), collection.load_facts(folder) or [])
                                            for folder in folders], effective)
        row = collection.platform(name)
    record = collection.gamelist_record(name)
    files = row.files
    if len(folders) > 1 and state != NOT_SCANNED:
        files = sum(collection.platform(folder).files or 0 for folder in folders)
    return OverviewRow(name, state, files, row.games, row.marked,
                       row.last_scan, row.has_own_config, has_game_files(stamps),
                       None if state == NOT_SCANNED else sum(collection.info_count(folder) for folder in folders),
                       None if record is None else len(record["problems"]), row.removed,
                       None if state == NOT_SCANNED else row.info_points, sources=folders[1:],
                       own_files=row.files, own_state=own_state)


def game_file_count(names) -> int:
    """How many of the files are game files in the sense of has_game_files (side files do not count)."""
    from workbench_gamelist import is_no_game_file

    sizes = names if isinstance(names, dict) else {}
    return sum(1 for name in names if Path(name).suffix.casefold() not in PLATFORM_SIDE_EXTENSIONS
               and not is_no_game_file(name, (sizes.get(name) or (None,))[0]))


def has_game_files(names) -> bool:
    """At least one file that is no side file such as info.txt, a picture or a PDF, and no helper file of a
    frontend or empty file (Merkliste 45: easyrpg with only Scan_for_new_games.easyrpg and an empty menu.ldb
    holds no game). names: file names, or a folder listing (name -> (size, time)), whose sizes then count."""
    from workbench_gamelist import is_no_game_file

    sizes = names if isinstance(names, dict) else {}
    return any(Path(name).suffix.casefold() not in PLATFORM_SIDE_EXTENSIONS
               and not is_no_game_file(name, (sizes.get(name) or (None,))[0]) for name in names)


class ScanCancelled(Exception):
    """Raised by a progress callback to stop a batch scan; finished platforms stay saved."""


def scan_all(root: Path, full: bool = False, progress=None, config: Config | None = None,
             finished_row=None, only: str | None = None, outdated: bool = False) -> list[tuple[str, int, int]]:
    """Scans every platform folder one after the other and saves each at once; with only, the folders
    analysed together with that one (r in the overview: the folders that go into it, its subfolders). outdated: only
    the folders that changed since their scan or were never scanned.

    progress(platform, number, count, done, total) reports the state; it may raise ScanCancelled.
    With a configuration, finished_row(OverviewRow) gets each platform's numbers as soon as it is done.
    Returns (platform, files, files read) for every finished platform. Never deletes anything.
    """
    finished = []
    with Collection(root) as collection:
        if only is not None:
            folders = [folder_path(root, key) for key in collection.members(only) if folder_path(root, key).is_dir()]
        else:
            folders = [directory for directory in collection.platform_folders()
                       if not collection.is_no_games(collection.key(directory))]
            # Integrated collection subfolders (famicom/# PT-BR #) are scanned right after their platform.
            integrated = sorted(key for key in collection.merges()
                                if "/" in key and folder_path(root, key).is_dir())
            folders = [path for directory in folders
                       for path in (directory, *(folder_path(root, key) for key in integrated
                                                if key.split("/", 1)[0] == collection.key(directory)))]
        if outdated:
            from concurrent.futures import ThreadPoolExecutor

            with ThreadPoolExecutor(max_workers=8) as pool:  # side by side: a NAS lets one wait for each listing
                stamps = list(pool.map(lambda path: (_stamps(path), _gamelist_stamp(path)), folders))
            folders = [path for path, stamp in zip(folders, stamps)
                       if collection.state(path, *stamp) in (NOT_SCANNED, CHANGED)]
        for number, directory in enumerate(folders, 1):
            key = collection.key(directory)

            def report(done, total, key=key, number=number):
                if progress:
                    progress(key, number, len(folders), done, total)

            read = scan_platform(collection, directory, report, full=full)
            finished.append((key, collection.platform(key).files or 0, read))
            if "/" in key:
                continue  # its numbers are those of the platform it goes into
            if config is not None:
                row = _overview_row(collection, directory, config)
                if finished_row is not None:
                    finished_row(row)
    return finished


# j in the overview: merging two platforms ------------------------------------------------------

def _same_content(first: Path, second: Path) -> bool:
    try:
        if not first.is_file() or not second.is_file() or first.stat().st_size != second.stat().st_size:
            return False
        digests = []
        for path in (first, second):
            digest = hashlib.sha256()
            with path.open("rb") as handle:
                for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                    digest.update(chunk)
            digests.append(digest.hexdigest())
        return digests[0] == digests[1]
    except OSError:
        return False


def _with_suffix_tag(relative: str, tag: str, taken) -> str:
    """"Contra (Japan).nes" -> "Contra (Japan) [famicom].nes", or [famicom 2] and so on if that is taken too."""
    path = PurePosixPath(relative)
    number = 1
    while True:
        label = tag if number == 1 else f"{tag} {number}"
        candidate = str(path.with_name(f"{path.stem} [{label}]{path.suffix}"))
        if not taken(candidate):
            return candidate
        number += 1


def rows_below(row, rows: dict) -> list:
    """The overview rows shown below a platform: the folders that go into it (planned merge, integrated
    collection subfolders), then the collection subfolders left out of it and of those folders."""
    below = [rows[folder] for folder in getattr(row, "sources", None) or () if folder in rows]
    owners = {row.folder, *(item.folder for item in below)}
    below += [item for item in rows.values() if getattr(item, "parent", None) in owners and not item.merged_into]
    return below


def platform_matches(row, rows: dict, pattern: str) -> bool:
    """The overview's filter (Merkliste 143): the platform's name, its system, its manufacturer and the names of the
    folders below it (PORTS, SFC)."""
    from rom_cleanup_workbench import text_matches
    from workbench_platforms import manufacturer_label

    if not pattern.strip():
        return True
    return text_matches([golden_target(row), shown_key(row.folder), row.system or "",
                         manufacturer_label(row.system or row.folder) or "",
                         *(shown_key(below.folder) for below in rows_below(row, rows))], pattern)


OWN_ROW = "*own*"  # + a platform's key: the row below its heading that stands for the folder itself (Merkliste 72)


def own_folder_row(row) -> OverviewRow:
    """What the row of a platform's own folder below its heading shows (Merkliste 107): its files, its last scan
    and its state, as the folders that go into the platform show theirs. Games, deletions and metadata are
    decided over all folders of the platform and stand in the heading."""
    files = row.files if getattr(row, "own_files", None) is None else row.own_files
    return OverviewRow(row.folder, getattr(row, "own_state", None) or row.state, files, last_scan=row.last_scan,
                       has_games=row.has_games, merged_into=row.folder)


def platform_heading(row) -> str:
    """The heading row of a platform in the overview (Merkliste 72): the name it gets in the golden copy; a star
    for own settings. Below it stand its folders, the own one first (own_folder_label)."""
    return golden_target(row) + (" *" if getattr(row, "has_own_config", False) else "")


def own_folder_label(row, root: Path) -> str:
    """The platform's own folder below its heading, with the collection it comes from: "Main: tg16cd  →
    tg16cd", "Handheld: SFC  → snes" (Merkliste 72)."""
    source, folder = split_key(row.folder)
    return f"{source or Path(root).name}: {folder}  → {golden_target(row)}"


def name_labels(row, root: Path) -> list[tuple[bool, str]]:
    """The names a row of the overview really shows, for the width of their column (Merkliste 265): (below a
    heading, name). A platform has its heading and its own folder; a folder below another one only its own name,
    which each version writes itself ("")."""
    if getattr(row, "parent", None):  # without its note, which takes only the room there is (266)
        return [(True, subfolder_label(row))]
    if getattr(row, "merged_into", None):
        return [(True, "")]
    return [(False, platform_heading(row)), (True, own_folder_label(row, root))]


def own_row_folder(key: str) -> str:
    """The platform a row of the overview stands for: the own-folder row (OWN_ROW) for its platform."""
    return key[len(OWN_ROW):] if key.startswith(OWN_ROW) else key


def subfolder_label(row) -> str:
    """famicom/# PT-BR # -> "# PT-BR #  → famicom" when integrated, "# PT-BR #  (not integrated)" else. A
    subfolder of a platform that goes into another one keeps its platform's name: sfc/Featured Games and
    snes/Featured Games both stand under snes (Merkliste 49)."""
    from translations import tr

    name = shown_key(row.folder) if getattr(row, "parent_merged", False) else row.folder.rsplit("/", 1)[-1]
    if getattr(row, "unassignable", False):
        return f"{name}  ({tr('overview.unassignable', file=tr('distribute.list_file'))})"
    return f"{name}  → {row.merged_into}" if row.merged_into else f"{name}  ({tr('overview.subfolder_off')})"


def subfolder_note(row) -> str:
    """What a collection subfolder that is not integrated holds, in a few words (Merkliste 266); "" if unknown."""
    from workbench_names import folder_note

    return folder_note(row.folder) if getattr(row, "parent", None) and not row.merged_into else ""


def golden_target(row) -> str:
    """The folder name a platform gets in the golden copy: the one planned with F2, else the standard name
    of its system (Knulli/Batocera), else its own."""
    from workbench_platforms import BATOCERA, target_name

    if getattr(row, "golden_name", None):
        return row.golden_name
    if row.system:
        return target_name(row.system, BATOCERA) or plain_name(row.folder)
    return plain_name(row.folder)


def name_tip(row) -> str:
    """The tooltip of "Name in the golden copy...": what it does, and where it cannot be chosen, why."""
    from translations import tr

    text = tr("overview.rename_tip")
    if row is not None and row.can_be_named:
        return text
    if row is not None and row.system is not None and row.parent is None:
        return text + "\n\n" + tr("rename.has_system", folder=row.folder, system=row.system)
    return text + "\n\n" + tr("overview.rename_locked")


# j in the overview: planning a merge -------------------------------------------------------------

def plan_merge(root: Path, source: str, target: str) -> str | None:
    """j: source goes into target in the golden copy and both are analysed as one platform (duplicates
    across them). Only the database changes. Returns why it cannot be planned, or None.

    A target that goes into a third folder itself hands source on to that one; folders that went into
    source go along into target."""
    from translations import tr

    with Collection(root) as collection:
        target = collection.merge_target(target) or target
        if source == target:
            return tr("merge.same", source=source)
        for folder in (source, target):
            if collection.is_no_games(folder):
                return tr("merge.no_games", platform=folder)
        collection.plan_merge(source, target)
    return None


def unplan_merge(root: Path, source: str) -> str | None:
    """j on a folder that goes into another: the merge is taken back, and the folder stays a platform of its
    own (also where it would join the folders of its system by itself). Returns the folder it went into."""
    with Collection(root) as collection:
        target = collection.merge_target(source)
        collection.plan_merge(source, None)
        collection.set_apart(source, True)
    return target


# F2 in the overview: planning the folder name of the golden copy ------------------------------------

_NOT_IN_NAMES = set('<>:"/\\|?*')


def name_problem(name: str) -> str | None:
    """Why name cannot be a platform folder's name, or None."""
    from translations import tr

    if not name:
        return tr("rename.empty")
    if (any(char in _NOT_IN_NAMES or ord(char) < 32 for char in name) or name in (".", "..")
            or name.endswith((".", " "))):
        return tr("rename.invalid", new=name)
    if name.startswith(".") or name.casefold().startswith("gamelist"):
        return tr("rename.reserved", new=name)
    return None


def plan_name(root: Path, folder: str, name: str | None, config: Config) -> str | None:
    """F2: the name folder gets in the golden copy; empty or None takes it back. Only for folders without a
    known system (the system names the others; t changes it). Only the database changes; returns why it
    cannot be planned, or None."""
    from translations import tr

    name = (name or "").strip()
    rows = {row.folder: row for row in overview(root, config)}
    row = rows.get(folder)
    if row is None:
        return tr("rename.missing", old=folder)
    if row.system is not None:
        return tr("rename.has_system", folder=folder, system=row.system)
    if name and name != folder:
        problem = name_problem(name)
        if problem:
            return problem
        for other in rows.values():
            if other.folder != folder and not other.merged_into and other.folder not in row.sources and (
                    golden_target(other).casefold() == name.casefold()):
                return tr("rename.taken", new=name, folder=other.folder)
    with Collection(root) as collection:
        collection.set_golden_name(folder, name if name and name != folder else None)
    return None


# v: planning the merges of the folders of one system -------------------------------------------------


@dataclass
class NormalizeStep:
    """One folder that goes into the folder of the same system (merge planned, nothing moves)."""

    folder: str
    system: str
    target: str  # the folder that receives it: the one of the standard name, else the first by name


@dataclass
class NormalizePlan:
    """What v would plan: steps in the order shown."""

    root: Path
    steps: list

    def choices(self) -> list[tuple[str, bool]]:
        """The check boxes of the question: one per step, all ticked."""
        from translations import tr

        return [(tr("normalize.merge_step", folder=step.folder, target=step.target), True) for step in self.steps]

    def message(self) -> str:
        from translations import tr

        return "\n\n".join([tr("normalize.question", count=len(self.steps)), tr("normalize.rules")])


def normalize_plan(root: Path, config: Config) -> NormalizePlan:
    """v: plans that the folders of one system go into one (genesis and md into megadrive), so that they
    are analysed as one platform and land in one folder of the golden copy. Reads, changes nothing.

    The folder of the standard name receives the others; without one, the first by name. Folders that go
    into another already, without games or without a known system stay out; so do variants (snesh),
    which are systems of their own."""
    rows = overview(root, config)
    by_system: dict[str, list] = {}
    for row in rows:
        if not row.has_games or row.state in NO_GAMES_STATES or row.system is None or row.merged_into:
            continue
        by_system.setdefault(row.system, []).append(row)
    plan = NormalizePlan(Path(root), [])
    for system, members in sorted(by_system.items()):
        if len(members) < 2:
            continue
        members.sort(key=lambda row: (row.folder.strip().casefold() != system.casefold(), row.folder.casefold()))
        head = members[0]
        plan.steps += [NormalizeStep(row.folder, system, head.folder) for row in members[1:]]
    return plan


def run_normalize(plan: NormalizePlan, chosen: list[bool] | None = None) -> list[tuple[str, str]]:
    """Plans the chosen merges; returns them as (folder, target). Only the database changes."""
    steps = [step for step, take in zip(plan.steps, chosen or [True] * len(plan.steps)) if take]
    done = []
    for step in steps:
        if plan_merge(plan.root, step.folder, step.target) is None:
            done.append((step.folder, step.target))
    return done


def _platform_dirs(root: Path) -> list[Path]:
    with Collection(root) as collection:
        return collection.platform_folders()


def confirmed_saves_of(root: Path, directory: Path, from_settings: dict[str, int]) -> dict[str, int]:
    """The confirmed files of a platform, keyed as save_file_key does.

    Files confirmed before the collection existed (in the settings file) are taken over once.
    """
    from rom_cleanup_workbench import save_file_key

    directory = _path(directory)
    own = os.path.normcase(os.path.abspath(directory))
    older = {Path(key).name: size for key, size in from_settings.items()
             if os.path.normcase(os.path.dirname(key)) == own}
    with Collection(root) as collection:
        known = collection.confirmed(collection.key(directory))
        new = {name: size for name, size in older.items() if name not in known}
        if new:
            collection.add_confirmed(collection.key(directory), new)
            known.update(new)
    return {savefile_key(directory / name): size for name, size in known.items()}


# A platform's own settings --------------------------------------------------------------------

OWN_KEYS = ("region_priority", "delete_tags", "prefer_zip", "prefer_played")


def with_own_settings(config: Config, own: dict | None) -> Config:
    """The default configuration with the platform's own priority, delete keywords and ZIP choice."""
    if not own:
        return config
    from dataclasses import replace

    return replace(config, **{key: own[key] for key in OWN_KEYS if key in own})


def platform_config(root: Path, directory: Path, config: Config) -> Config:
    with Collection(root) as collection:
        return with_own_settings(config, collection.own_config(collection.key(_path(directory))))


def settings_for(config_file, root: Path | None, platform: str | None, own: bool | None = None) -> tuple[dict, bool]:
    """The values the settings show: the default file, or a platform's own values.

    own None: as stored; True/False: show those values (a new own configuration starts from the default).
    Returns (values, own).
    """
    values = config_file.read()
    if root is None or platform is None:
        return values, False
    with Collection(root) as collection:
        stored = collection.own_config(platform)
    if own is None:
        own = stored is not None
    if own and stored:
        values = dict(values, **{key: stored[key] for key in OWN_KEYS if key in stored})
    return values, bool(own)


def save_settings_for(config_file, root: Path | None, platform: str | None, own: bool, language: str,
                      region_priority: list[str], delete_tags: list[str], prefer_zip: bool,
                      prefer_played: bool | None = None) -> None:
    """Saves the settings: into the default file, or as the platform's own (the language always into the file)."""
    from rom_cleanup_workbench import Config, _clean_names
    from translations import tr

    if root is None or platform is None or not own:
        config_file.write(language, region_priority, delete_tags, prefer_zip, prefer_played)
        if root is not None and platform is not None:
            with Collection(root) as collection:
                collection.set_own_config(platform, None)
        return
    regions = _clean_names(region_priority)
    if not regions:
        raise ValueError(tr("settings.no_regions"))
    tags = _clean_names(delete_tags)
    Config(regions, {}, tags, [], prefer_zip=bool(prefer_zip))  # the same checks as for the file
    current = config_file.read()
    config_file.write(language, current["region_priority"], current["delete_tags"], current["prefer_zip"],
                      current["prefer_played"])
    if prefer_played is None:
        prefer_played = current["prefer_played"]
    with Collection(root) as collection:
        collection.set_own_config(platform, {"region_priority": regions, "delete_tags": tags,
                                             "prefer_zip": bool(prefer_zip),
                                             "prefer_played": bool(prefer_played)})


def settings_location(config_file, root: Path | None, own: bool) -> str:
    """Where the settings are saved: the configuration file, or a platform's own in the database."""
    from translations import tr

    if own and root is not None:
        return tr("settings.saved_in_db", file=Path(config_file.path).name)
    return tr("settings.file", path=config_file.path)


def platform_label(directory: Path | None) -> str:
    """The open platform's name for "Platform: ...", with * if it has its own settings (as in the overview)."""
    if directory is None:
        return ""
    directory = _path(directory)
    root = collection_root(directory)
    if root is None:
        return directory.name
    with Collection(root) as collection:
        own = collection.own_config(collection.key(directory)) is not None
    return directory.name + (" *" if own else "")


def sort_rows(rows: list, column: str, descending: bool) -> list:
    """The overview's rows in the chosen order; rows without numbers (never scanned) always come last."""
    def name(row):  # a platform of an included collection among the own ones ("+Paket2|gb" as gb)
        return (plain_name(row.folder).casefold(), row.folder.casefold())

    if column == "platform":
        return sorted(rows, key=name, reverse=descending)
    known = [row for row in rows if getattr(row, column) is not None]
    unknown = [row for row in rows if getattr(row, column) is None]
    known.sort(key=lambda row: (getattr(row, column), name(row)), reverse=descending)
    return known + sorted(unknown, key=name)


def toggle_no_games(root: Path, folder: str, config: Config) -> OverviewRow:
    """Key n in the overview: a folder goes from normal to "no games" (copied whole into the golden copy),
    then to "left out" (not in the golden copy at all, Merkliste 64), then back; returns its new row. A folder without games
    is no part of a planned merge: it leaves the one it went into, and the platform folders that went into it
    come out as well (sms into a mastersystem without games). Its own subfolders keep their plan."""
    with Collection(root) as collection:
        no_games = 2 if collection.is_no_games(folder) and not collection.is_omitted(folder) else (
            0 if collection.is_no_games(folder) else 1)
        if no_games == 1:
            if collection.merge_target(folder):
                collection.plan_merge(folder, None)
            for member in collection.members(folder)[1:]:
                if "/" not in member:
                    collection.plan_merge(member, None)
        collection.set_no_games(folder, no_games)
        return _overview_row(collection, folder_path(root, folder), config)


# Stage 3: the game view, "no game" by hand and the report ------------------------------------------

def load_game_info(directory: Path | None) -> dict[str, dict]:
    """rom -> what the database knows about it; empty for a folder on its own."""
    if directory is None:
        return {}
    directory = _path(directory)
    root = root_of(directory)
    if root is None:
        return {}
    with Collection(root) as collection:  # a planned merge: those of all its folders
        return members_info(collection, collection.members(collection.key(directory)))


def toggle_no_game(directory: Path, roms: list) -> bool | None:
    """n: the files become "no game", or games again if all of them already are. Returns the new
    state; None if the folder is no platform of a collection or no file is given. A rom is a name in
    directory, or a path: then its own folder counts (a planned merge has several)."""
    directory = _path(directory)
    root = root_of(directory)
    if root is None or not roms:
        return None
    with Collection(root) as collection:
        places = [collection.place_of(directory, rom) if isinstance(rom, Path) else (collection.key(directory), rom)
                  for rom in roms]
        infos = {folder: collection.game_info(folder) for folder in {folder for folder, _rom in places}}
        no_game = not all(infos[folder].get(rom, {}).get("kind") == "no_game" for folder, rom in places)
        for folder, rom in places:
            collection.set_no_game(folder, rom, no_game)
    return no_game


def gamelist_report(directory: Path | None) -> dict | None:
    """For g: what the last gamelist.xml did not take over, its notes, ROMs without information,
    media without a ROM and the files that are no game; None for a folder on its own."""
    if directory is None:
        return None
    directory = _path(directory)
    root = collection_root(directory)
    if root is None:
        return None
    with Collection(root) as collection:
        record = collection.gamelist_record(collection.key(directory))
        info = collection.game_info(collection.key(directory))
        platform_id = collection._platform_id(collection.key(directory), create=False)
        unassigned = [] if platform_id is None else collection._db.execute(
            "SELECT category, path FROM media WHERE platform_id = ? AND rom IS NULL ORDER BY path",
            (platform_id,)).fetchall()
        equivalent = [] if platform_id is None else collection._db.execute(
            "SELECT rom, path FROM media WHERE platform_id = ? AND origin = 'equivalent' ORDER BY rom, path",
            (platform_id,)).fetchall()
    from workbench_view import shows_info

    return {
        "source": (record or {}).get("source"),
        "has_gamelist": record is not None,
        "problems": record["problems"] if record else [],
        "notes": record["notes"] if record else [],
        "without_info": sorted((rom for rom, item in info.items() if item["kind"] == "game" and not shows_info(item)),
                               key=str.casefold),
        "unassigned": [tuple(row) for row in unassigned],
        "equivalent": [tuple(row) for row in equivalent],
        "no_games": sorted((rom for rom, item in info.items() if item["kind"] == "no_game"), key=str.casefold),
    }


# Stage 5: writing the gamelist.xml ------------------------------------------------------------------

def assign_system(root: Path, folder: str, name: str, config: Config) -> tuple[OverviewRow | None, str]:
    """Key t in the overview: the system a platform folder holds, by hand. name: a standard name or any
    known spelling (SFC, genesis); empty: recognize it by the folder's name again. Returns the platform's
    new row (None if nothing changed) and what to tell."""
    from translations import tr
    from workbench_platforms import system_of

    name = name.strip()
    with Collection(root) as collection:
        if collection.is_no_games(folder):
            return None, tr("system.no_games", platform=folder)
        system = system_of(name) if name else None
        if name and system is None:
            return None, tr("system.unknown", name=name)
        collection.assign_system(folder, system)
        row = _overview_row(collection, folder_path(root, folder), config)
    if system is None:
        return row, tr("system.recognized", platform=folder, system=row.system or tr("system.none"))
    return row, tr("system.assigned", platform=folder, system=system)


def platform_row(root: Path, folder: str, config: Config) -> OverviewRow:
    """One platform's overview row, as it is now."""
    with Collection(root) as collection:
        return _overview_row(collection, folder_path(root, folder), config)


def edit_game(directory: Path, rom, form: dict) -> list[str]:
    """Saves a filled-in edit form for a ROM; ValueError if a value is wrong. Returns the changed columns.
    rom: a name in directory, or a path: then its own folder counts (a planned merge has several)."""
    from workbench_view import parse_form

    directory = _path(directory)
    root = root_of(directory)
    if root is None:
        from translations import tr

        raise ValueError(tr("game.only_collection"))
    values = parse_form(form)
    with Collection(root) as collection:
        folder, name = (collection.place_of(directory, rom) if isinstance(rom, Path)
                        else (collection.key(directory), rom))
        return collection.save_edits(folder, name, values)


def gamelist_path(directory: Path) -> Path:
    """Where the platform's gamelist.xml is read and written: the place recorded, the one found, or
    the platform folder."""
    from workbench_gamelist import GAMELIST_NAME, find_gamelist

    directory = _path(directory)
    root = collection_root(directory)
    if root is not None:
        with Collection(root) as collection:
            record = collection.gamelist_record(collection.key(directory))
        if record and record.get("source"):
            return Path(record["source"])
    return find_gamelist(directory) or directory / GAMELIST_NAME

