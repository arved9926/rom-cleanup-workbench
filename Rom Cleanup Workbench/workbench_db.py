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
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path, PurePosixPath

from rom_cleanup_workbench import (
    Config, FileFacts, GroupResult, ZipMember, _is_hidden, decide, known_checksums, read_facts, rom_files, rom_files_with_stat,
    scan_facts, settle_kept_by_hand,
)

# The state of a platform in the overview.
NOT_SCANNED = "not_scanned"
NO_GAMES = "no_games"  # set by hand: the folder holds no games; never scanned, never opened
CURRENT = "current"
CHANGED = "changed"

DATABASE_FOLDER = ".rom_cleanup_workbench"
DATABASE_NAME = "rom_cleanup_workbench.sqlite"
SCHEMA_VERSION = 9  # 2: platforms.no_games; 3: game_info, media, gamelist_files; 4: gamelist_files.source;
# 5: platforms.removed; 6: game_info.donor_json; 8: platforms.info_points (7, never released: info_games);
# 9: platforms.system
_UNREAD = object()  # a stamp not read yet (None means: there is no gamelist.xml)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS schema_info (version INTEGER NOT NULL);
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
    system TEXT  -- the system assigned by hand (a standard name of workbench_platforms); NULL: recognized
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
    UNIQUE (platform_id, rom, category, path)
);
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


@dataclass(frozen=True)
class Repository:
    folder: Path
    originals: Path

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
    repository = Repository(folder, folder / originals)  # an absolute path replaces the folder
    _repositories[_same_key(repository.originals)] = folder
    return repository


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


def create_repository(folder: Path, originals: Path) -> tuple[Repository, bool]:
    """Makes folder the game repository of the roms folder originals; nothing is written into originals.

    A database of version 0.24 in the roms folder is copied (it stays where it is). Returns the
    repository and whether such a database was taken over.
    """
    folder, originals = Path(folder), Path(originals)
    if not originals.is_dir():
        raise ValueError(tr_error("repository.no_originals", originals=originals))
    if _inside(folder, originals):
        raise ValueError(tr_error("repository.inside_originals", folder=folder, originals=originals))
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
        json.dump({"originals": reference}, handle, indent=2)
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

    def close(self) -> None:
        self._db.close()

    def __enter__(self) -> "Collection":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    # Platforms ------------------------------------------------------------------------------

    def platform_folders(self) -> list[Path]:
        """The subfolders that are platforms: not hidden, not the database, not gamelist..."""
        folders = []
        try:
            children = list(self.root.iterdir())
        except OSError:
            return []
        for child in children:
            if not child.is_dir() or child.name == DATABASE_FOLDER or _is_hidden(child):
                continue
            if child.name.casefold().startswith("gamelist"):
                continue
            folders.append(child)
        return sorted(folders, key=lambda path: path.name.casefold())

    def forget_missing(self) -> list[str]:
        """The folder is what counts: drops every platform whose folder is gone, with its files, its
        changes by hand, its confirmed saves, its own settings and its "no games" mark. Nothing is
        dropped while the roms folder itself cannot be reached (a share that is offline, say)."""
        if not self.root.is_dir():
            return []
        gone = [folder for (folder,) in self._db.execute("SELECT folder FROM platforms")
                if not (self.root / folder).is_dir()]
        if gone:
            with self._db:  # files, zip members, saves and changes by hand go with it (ON DELETE CASCADE)
                self._db.executemany("DELETE FROM platforms WHERE folder = ?", [(folder,) for folder in gone])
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
        directory = Path(directory)
        if self.is_no_games(directory.name):
            return NO_GAMES
        if self.platform(directory.name).last_scan is None:
            return NOT_SCANNED
        if stamps is None:
            stamps = _stamps(directory)
        if stamps != self.file_stamps(directory.name):
            return CHANGED
        return CHANGED if gamelist_changed(self, directory, gamelist_stamp) else CURRENT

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

    def clear_moves(self, folder: str) -> None:
        """Forgets the pending k and x; a file kept by hand since a cleanup ("kept") stays kept."""
        platform_id = self._platform_id(folder, create=False)
        if platform_id is not None:
            with self._db:
                self._db.execute("DELETE FROM manual_moves WHERE platform_id = ? AND decision != 'kept'",
                                 (platform_id,))

    def settle_moves(self, folder: str) -> None:
        """After a cleanup: the files kept by hand stay kept ("kept"); the x are carried out."""
        platform_id = self._platform_id(folder, create=False)
        if platform_id is not None:
            with self._db:
                self._db.execute("UPDATE manual_moves SET decision = 'kept' WHERE platform_id = ? AND decision = 'keep'",
                                 (platform_id,))
                self._db.execute("DELETE FROM manual_moves WHERE platform_id = ? AND decision = 'delete'",
                                 (platform_id,))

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
        from workbench_gamelist import COLUMNS

        platform_id = self._platform_id(folder)
        moment = (when or datetime.now()).isoformat(timespec="seconds")
        with self._db:
            if not gamelist.unreadable:
                edited, old_extra, donors = {}, {}, {}
                for rom, value, extra_json, donor_json in self._db.execute(
                        "SELECT rom, edited_json, extra_json, donor_json FROM game_info WHERE platform_id = ?",
                        (platform_id,)):
                    edited[rom] = set(json.loads(value or "[]"))
                    old_extra[rom] = json.loads(extra_json or "[]")
                    donors[rom] = json.loads(donor_json or "{}")
                for entry in gamelist.entries:
                    keep = set(edited.get(entry.rom, set()))
                    donor = dict(donors.get(entry.rom, {}))
                    has_genreid = any(item[0] == "genreid" for item in entry.extra)
                    for column in list(donor):  # taken from another collection: stays unless the gamelist has it
                        if entry.values.get(column) not in (None, "") or (column == "genreid" and has_genreid):
                            del donor[column]
                        else:
                            keep.add(column)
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

    def mark_gamelist_written(self, folder: str, stamp: tuple, sha256: str, entries: int, provider: list) -> None:
        """The gamelist.xml was written from the database: it counts as read, without problems."""
        platform_id = self._platform_id(folder)
        moment = datetime.now().isoformat(timespec="seconds")
        with self._db:
            self._db.execute(
                "INSERT INTO gamelist_files (platform_id, size, mtime_ns, sha256, imported_at, provider_json, entries, "
                "problems_json, notes_json) VALUES (?, ?, ?, ?, ?, ?, ?, '[]', '[]') ON CONFLICT (platform_id) DO UPDATE "
                "SET size = excluded.size, mtime_ns = excluded.mtime_ns, sha256 = excluded.sha256, "
                "imported_at = excluded.imported_at, provider_json = excluded.provider_json, entries = excluded.entries, "
                "problems_json = '[]', notes_json = '[]'",
                (platform_id, stamp[0], stamp[1], sha256, moment, json.dumps(provider, ensure_ascii=False), entries))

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
        directory = Path(directory)
        rom_names = set(rom_names)
        rows = self._db.execute("SELECT rom, kind FROM game_info WHERE platform_id = ?", (platform_id,)).fetchall()
        gone = [rom for rom, kind in rows
                if ((not (directory / rom).is_dir()) if kind == "folder" else rom not in rom_names)]
        known = {rom for rom, _kind in rows} - set(gone)
        media = self._db.execute("SELECT rom, category, path FROM media WHERE platform_id = ?",
                                 (platform_id,)).fetchall()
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
        new = []
        for rom in rom_names:
            if rom in rows:
                continue
            kind = "no_game" if is_bios(rom) else "game"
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
        from workbench_gamelist import title_of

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
            values.update(rom=row[0], kind=row[1], xml_id=row[-5], extra=json.loads(row[-4] or "[]"),
                          created=bool(row[-3]), edited=set(json.loads(row[-2] or "[]")) - {"kind"}, media={},
                          donor=json.loads(row[-1] or "{}"))
            info[row[0]] = values
        for rom, category, path in self._db.execute("SELECT rom, category, path FROM media WHERE platform_id = ? "
                                                    "ORDER BY category, path", (platform_id,)):
            if rom in info:
                info[rom]["media"].setdefault(category, []).append(path)
        return info

    # Summary for the overview ------------------------------------------------------------------

    def save_summary(self, folder: str, games: int, marked: int, removed: int | None = None,
                     info_points: int | None = None, *, key: str) -> None:
        """The numbers of the overview, with the settings and information (key) they were computed with."""
        platform_id = self._platform_id(folder)
        with self._db:
            self._db.execute("UPDATE platforms SET games = ?, marked = ?, removed = ?, info_points = ?, "
                             "summary_key = ? WHERE id = ?", (games, marked, removed, info_points, key, platform_id))

    # Enriching from another collection -----------------------------------------------------------

    def enrich(self, folder: str, rom: str, values: dict, genreid: str | None, media: list, source: str) -> None:
        """Fills empty fields of a ROM's entry (creating it if needed) and records where they came from.

        values: column -> value; genreid: the genre number for the extra tags; media: [(category, path)]
        of copied files, relative to the platform folder. The caller commits (one transaction per
        platform: on a network drive every commit costs time).
        """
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
                             "VALUES (?, ?, ?, ?, 'found')", (platform_id, rom, category, path))
        self._db.execute("UPDATE platforms SET summary_key = NULL WHERE id = ?", (platform_id,))

    # Merging two platforms -----------------------------------------------------------------------

    def merge_platform(self, source: str, target: str, moved: dict[str, str], dropped: set[str],
                       remove_source: bool) -> None:
        """Hands the source's entries to the target, in one transaction.

        moved: path in the source -> path in the target (relative, with "/"); dropped: paths whose file
        the target holds with the same content. Information about a dropped ROM fills what the target's
        entry lacks; favorite, play time and play count take the larger value.
        """
        from workbench_gamelist import COLUMNS

        source_id = self._platform_id(source, create=False)
        target_id = self._platform_id(target, create=False)
        if source_id is None or target_id is None:
            return

        def where_to(path: str | None) -> str | None:
            if path is None:
                return None
            key = path[2:] if path.startswith("./") else path
            return moved.get(key, key if key in dropped else None)

        with self._db:
            db = self._db
            for old, new in moved.items():
                if "/" not in old:
                    db.execute("UPDATE files SET platform_id = ?, name = ? WHERE platform_id = ? AND name = ?",
                               (target_id, new, source_id, old))
            for table in ("confirmed_saves", "manual_moves"):
                for old, new in [*moved.items(), *((name, name) for name in dropped)]:
                    if "/" not in old:
                        db.execute(f"UPDATE OR IGNORE {table} SET platform_id = ?, name = ? "
                                   f"WHERE platform_id = ? AND name = ?", (target_id, new, source_id, old))
                        db.execute(f"DELETE FROM {table} WHERE platform_id = ? AND name = ?", (source_id, old))
            for name in dropped:  # the target's own entry of the same file stays
                if "/" not in name:
                    db.execute("DELETE FROM files WHERE platform_id = ? AND name = ?", (source_id, name))
            columns = ("kind", *COLUMNS, "xml_id", "extra_json", "edited_json", "created", "donor_json")
            rows = db.execute(f"SELECT rom, {', '.join(columns)} FROM game_info WHERE platform_id = ?",
                              (source_id,)).fetchall()
            for rom, *values in rows:
                new_rom = where_to(rom)
                if new_rom is None:
                    continue  # not moved: it stays with the source
                theirs = dict(zip(columns, values))
                found = db.execute(f"SELECT {', '.join(columns)} FROM game_info WHERE platform_id = ? AND rom = ?",
                                   (target_id, new_rom)).fetchone()
                if found is None:
                    db.execute("UPDATE game_info SET platform_id = ?, rom = ? WHERE platform_id = ? AND rom = ?",
                               (target_id, new_rom, source_id, rom))
                    continue
                ours = dict(zip(columns, found))
                for column in COLUMNS:
                    if column in ("favorite", "playcount", "playtime", "last_played"):
                        candidates = [value for value in (ours[column], theirs[column]) if value is not None]
                        ours[column] = max(candidates) if candidates else None
                    elif ours[column] in (None, "") and theirs[column] not in (None, ""):
                        ours[column] = theirs[column]
                edited = set(json.loads(ours["edited_json"] or "[]")) | set(json.loads(theirs["edited_json"] or "[]"))
                ours["edited_json"] = json.dumps(sorted(edited)) if edited else None
                ours["created"] = int(bool(ours["created"]) and bool(theirs["created"]))
                donor = {**json.loads(theirs["donor_json"] or "{}"), **json.loads(ours["donor_json"] or "{}")}
                ours["donor_json"] = json.dumps(donor, ensure_ascii=False) if donor else None
                db.execute(f"UPDATE game_info SET {', '.join(f'{column} = ?' for column in columns)} "
                           f"WHERE platform_id = ? AND rom = ?", (*ours.values(), target_id, new_rom))
                db.execute("DELETE FROM game_info WHERE platform_id = ? AND rom = ?", (source_id, rom))
            rows = db.execute("SELECT rowid, rom, path FROM media WHERE platform_id = ?", (source_id,)).fetchall()
            for rowid, rom, path in rows:
                new_rom = where_to(rom) if rom is not None else None
                if rom is not None and new_rom is None:
                    continue
                new_path = where_to(path) or path  # a medium outside the folder keeps its path
                db.execute("UPDATE OR IGNORE media SET platform_id = ?, rom = ?, path = ? WHERE rowid = ?",
                           (target_id, new_rom, new_path, rowid))
                db.execute("DELETE FROM media WHERE rowid = ? AND platform_id = ?", (rowid, source_id))
            if remove_source:
                db.execute("DELETE FROM platforms WHERE id = ?", (source_id,))
            else:
                db.execute("UPDATE platforms SET files = (SELECT COUNT(*) FROM files WHERE platform_id = ?), "
                           "summary_key = NULL WHERE id = ?", (source_id, source_id))
            db.execute("UPDATE platforms SET files = (SELECT COUNT(*) FROM files WHERE platform_id = ?), "
                       "summary_key = NULL WHERE id = ?", (target_id, target_id))

    def rename_platform(self, old: str, new: str, prefixes: list[tuple[str, str]]) -> int:
        """The platform keeps all it has under its new folder name, in one transaction.

        prefixes: (old, new) beginnings of paths outside the folder that moved with it (a frontend's
        gamelist and media folders), compared without case; the paths of media and of the gamelist.xml
        that begin with one get the new beginning. Returns how many media paths changed.
        """
        platform_id = self._platform_id(old, create=False)
        if platform_id is None:
            return 0

        def renamed(path: str | None) -> str | None:
            if not path:
                return None
            text = path.replace("\\", "/")
            for before, after in prefixes:
                if text.casefold().startswith(before.casefold()) and (
                        len(text) == len(before) or text[len(before)] == "/"):
                    result = after + text[len(before):]
                    return result.replace("/", "\\") if "\\" in path else result  # written as it was
            return None

        changed = 0
        with self._db:
            db = self._db
            # An entry by the new name is of a folder deleted earlier: the folder is what counts.
            db.execute("DELETE FROM platforms WHERE folder = ? AND id <> ?", (new, platform_id))
            db.execute("UPDATE platforms SET folder = ? WHERE id = ?", (new, platform_id))
            for rowid, path in db.execute("SELECT rowid, path FROM media WHERE platform_id = ?",
                                          (platform_id,)).fetchall():
                new_path = renamed(path)
                if new_path is not None:
                    db.execute("UPDATE OR IGNORE media SET path = ? WHERE rowid = ?", (new_path, rowid))
                    db.execute("DELETE FROM media WHERE rowid = ? AND path = ?", (rowid, path))
                    changed += 1
            row = db.execute("SELECT source FROM gamelist_files WHERE platform_id = ?", (platform_id,)).fetchone()
            if row and renamed(row[0]) is not None:
                db.execute("UPDATE gamelist_files SET source = ? WHERE platform_id = ?",
                           (str(Path(renamed(row[0]))), platform_id))
        return changed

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

    def set_no_games(self, folder: str, no_games: bool) -> None:
        """Marks a folder as holding no games; what the database knew about it is dropped."""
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

def collection_root(directory: Path) -> Path | None:
    """The roms folder of a game repository this platform folder belongs to; None for a folder on its own."""
    parent = Path(directory).parent
    return parent if repository_of(parent) is not None else None


def remember_folder(settings_path: Path, collection: Path | None, directory: Path | None) -> None:
    """On leaving: the roms folder in use (or the folder on its own) opens at the next start without a
    folder. Never stops the program from closing."""
    from workbench_state import save_last_collection

    folder = start_folder(collection or directory)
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
RULES_VERSION = 6


def config_key(config: Config) -> str:
    """Fingerprint of the settings that decide, so that the overview knows when to count again."""
    values = {
        "rules": RULES_VERSION,
        "region_priority": config.region_priority, "region_aliases": config.region_aliases,
        "delete_tags": config.delete_tags, "part_tags": config.part_tags, "prefer_zip": config.prefer_zip,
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
}


def metadata_score(fields: dict, categories) -> int:
    """The points of one ROM: the weights of the fields with a value and of the media it has."""
    score = 0
    for name, weight in METADATA_WEIGHTS.items():
        if name in _METADATA_MEDIA:
            present = bool(_METADATA_MEDIA[name] & set(categories))
        elif name == "rating":
            present = isinstance(fields.get(name), (int, float)) and fields[name] > 0
        else:
            present = str(fields.get(name) or "").strip() != ""
        score += weight if present else 0
    return score


def summary_of(results: list[GroupResult], points=None) -> tuple[int, int, int, int]:
    """Games, marked files, games of which nothing remains and the metadata points of all games (each game
    counts with its best file; points: rom -> its points), as the overview shows them."""
    from rom_cleanup_workbench import removes_whole_game

    points = points or {}
    return (len(results), sum(len(result.marked) for result in results),
            sum(1 for result in results if removes_whole_game(result)),
            sum(max((points.get(entry.path.name, 0) for entry in (*result.keep, *result.marked)), default=0)
                for result in results))


def summary_key(collection: "Collection", folder: str, config: Config) -> str:
    """config_key and the metadata of the ROMs: an edit, an import or enriching counts anew."""
    points = "\n".join(f"{rom}\t{score}" for rom, score in sorted(collection.metadata_points(folder).items()))
    return config_key(config) + hashlib.sha256(points.encode("utf-8")).hexdigest()[:8]


def _stamps(directory: Path) -> dict[str, tuple[int | None, int | None]]:
    try:
        return {path.name: (stat.st_size, stat.st_mtime_ns) for path, stat in rom_files_with_stat(directory)}
    except OSError:  # a folder that cannot be read counts as changed
        return {}


def quick_scan_facts(directory: Path, old: list[FileFacts], progress=None) -> tuple[list[FileFacts], int]:
    """Reads only new and changed files; unchanged ones (name, size, change time) keep their facts.

    Returns the facts and how many files were read. progress(done, total) counts all files.
    """
    known = {item.name: item for item in old}
    files = rom_files(directory)
    if progress:
        progress(0, len(files))
    facts, read = [], 0
    for done, path in enumerate(files, 1):
        try:
            stat = path.stat()
            stamp = (stat.st_size, stat.st_mtime_ns)
        except OSError:
            stamp = (None, None)
        item = known.get(path.name)
        if item is not None and (item.size, item.mtime_ns) == stamp and stamp != (None, None):
            facts.append(item)
        else:
            facts.append(read_facts(path))
            read += 1
        if progress:
            progress(done, len(files))
    return facts, read


def scan_platform(collection: "Collection", directory: Path, progress=None, full: bool = False) -> int:
    """Scans a platform and stores the facts: quickly (only changes) or fully. Returns the files read."""
    name = Path(directory).name
    old = None if full else collection.load_facts(name)
    if old is None:
        facts = scan_facts(directory, progress)
        read = len(facts)
    else:
        facts, read = quick_scan_facts(directory, old, progress)
    collection.save_facts(name, facts)
    collection.clear_moves(name)  # a new scan starts from the rules again, except for files kept by hand
    names = [item.name for item in facts]
    import_gamelist(collection, directory, names, force=full)
    update_media(collection, directory, names)
    return read


def update_media(collection: "Collection", directory: Path, rom_names) -> None:
    """Every ROM gets its row (an empty entry, or "no game" for a BIOS file), then the subfolders are
    searched for media the gamelist.xml does not link."""
    from workbench_gamelist import find_media

    name = Path(directory).name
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
    record = collection.gamelist_record(Path(directory).name)
    return record is None or (record["size"], record["mtime_ns"]) != stamp


def import_gamelist(collection: "Collection", directory: Path, rom_names, force: bool = False) -> bool:
    """Reads the platform's gamelist.xml if it changed (or force) and takes over what checks out.
    Afterwards information on ROMs and media that are gone is dropped. Returns whether it was read."""
    from workbench_gamelist import find_gamelist, read_gamelist

    directory = Path(directory)
    name = directory.name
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
    directory = Path(directory)
    root = collection_root(directory)
    if root is None:
        return ""
    with Collection(root) as collection:
        record = collection.gamelist_record(directory.name)
        assigned, unassigned = collection.media_counts(directory.name)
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
    is neither scanned nor opened (ValueError).
    """
    name = Path(directory).name
    with Collection(root) as collection:
        if collection.is_no_games(name):
            from translations import tr

            raise ValueError(tr("overview.no_games_locked", platform=name))
    with Collection(root) as collection:
        facts = None if rescan else collection.load_facts(name)
        if facts is None:
            scan_platform(collection, directory, progress, full=full)
            facts = collection.load_facts(name)
        results = decide(directory, facts, config)
        info = collection.game_info(name)
        prefer_known_twin(results, info)
        apply_played(results, info, config.prefer_played)
        collection.update_checksums(name, known_checksums(results))
        collection.save_summary(name, *summary_of(results, collection.metadata_points(name)),
                                key=summary_key(collection, name, config))
        _apply_moves(collection, name, facts, results, config)
    return results


def _apply_moves(collection: "Collection", name: str, facts: list[FileFacts], results: list[GroupResult],
                 config: Config) -> None:
    """Applies the remembered k and x; a move of a file that changed since is forgotten."""
    from rom_cleanup_workbench import Review

    moves = collection.moves(name)
    if not moves:
        return
    stamps = {item.name: (item.size, item.mtime_ns) for item in facts}
    review = Review(results, config)
    for result in results:
        for entry in list(result.keep + result.marked):
            move = moves.pop(entry.path.name, None)
            if move is None:
                continue
            size, mtime, decision = move
            if stamps.get(entry.path.name) != (size, mtime):
                collection.save_move(name, entry.path.name, None, None, None)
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
    with Collection(root) as collection:
        collection.save_move(Path(directory).name, entry.path.name, size, mtime, decision)


def record_changes(root: Path, directory: Path, deleted: list[str], renamed: list[tuple[str, str]],
                   results: list[GroupResult], config: Config, heirs: dict | None = None) -> tuple[int, int, list[str]]:
    """After Proceed: deleted and renamed files go into the database, and the overview numbers.

    The media of deleted ROMs are deleted as well, unless a remaining ROM uses them too; media named
    after a renamed ROM are renamed with it. Returns (media deleted, media renamed, errors).
    """
    name = Path(directory).name
    directory = Path(directory)
    errors: list[str] = []
    removed = renamed_media = 0
    # heirs (media_heirs, taken before deleting): a remaining file of the same game takes over media
    gone = set(deleted)
    heirs = {rom: kept for rom, kept in (heirs or {}).items() if rom in gone}
    with Collection(root) as collection:
        inherited = collection.inherited_media(name, heirs)
        if inherited:  # a remaining file of the same game takes over what would otherwise be lost
            with collection._db:
                platform_id = collection._platform_id(name)
                collection._db.executemany(
                    "INSERT OR IGNORE INTO media (platform_id, rom, category, path, origin) "
                    "VALUES (?, ?, ?, ?, 'equivalent')", [(platform_id, *item) for item in inherited])
        for path in collection.media_only_of(name, deleted):
            try:
                (directory / path).unlink()
                removed += 1
            except FileNotFoundError:
                pass
            except OSError as error:
                errors.append(f"{path}: {error}")
        collection.settle_moves(name)  # Proceed has carried out the changes by hand; k stays
        with collection._db:
            platform_id = collection._platform_id(name)
            collection._db.executemany("DELETE FROM manual_moves WHERE platform_id = ? AND name = ?",
                                       [(platform_id, gone_name) for gone_name in deleted])
        collection.remove_files(name, deleted)
        for old, new in renamed:
            try:
                mtime = (directory / new).stat().st_mtime_ns
            except OSError:
                mtime = None
            count, problems = collection.rename_media(name, directory, old, new)
            renamed_media += count
            errors.extend(problems)
            collection.rename_file(name, old, new, mtime)
        collection.save_summary(name, *summary_of(results, collection.metadata_points(name)),
                                key=summary_key(collection, name, config))
    return removed, renamed_media, errors


# Folders that hold only media: the category folders (images, videos, marquees, wheel ...) and these.
# A medium elsewhere, such as in a game's own folder, is never deleted as unused.
MEDIA_FOLDERS = frozenset({"media", "downloaded_images", "downloaded_media", "artwork", "boxart", "covers"})


def _in_media_folder(path: str) -> bool:
    """A medium inside the platform folder whose folders are all media folders (not the platform folder itself)."""
    from workbench_gamelist import category_of

    medium = PurePosixPath(path)
    if medium.is_absolute() or Path(path).is_absolute() or ".." in medium.parts:
        return False
    folders = medium.parts[:-1]
    return bool(folders) and all(part.casefold() in MEDIA_FOLDERS or category_of(part) for part in folders)


def unused_media(directory: Path) -> list[tuple[str, int | None]]:
    """The media files of a platform that nothing uses: no ROM of the folder is named like them and no
    gamelist.xml links them. Only files in media folders inside the platform folder count; media of the
    frontends outside the collection are never touched. Returns (path, size), sorted.

    The folder is read now and a changed gamelist.xml first, so that the answer is current. ValueError
    if the gamelist.xml cannot be read: without its links every medium would look unused.
    """
    from translations import tr
    from workbench_gamelist import find_media

    directory = Path(directory)
    root = collection_root(directory)
    if root is None:
        raise ValueError(tr("game.only_collection"))
    name = directory.name
    rom_names = [path.name for path in rom_files(directory)]
    with Collection(root) as collection:
        import_gamelist(collection, directory, rom_names)
        record = collection.gamelist_record(name)
        if record is not None and record["entries"] is None:
            raise ValueError(tr("media.unused_gamelist_unreadable", platform=name))
        known = collection.gamelist_media_paths(name)
    found = find_media(directory, rom_names, known)  # BIOS files too: their media are no orphans
    return sorted((path, stamp[0]) for _category, path, stamp in found.unassigned if _in_media_folder(path))


def delete_unused_media(directory: Path, paths: list[str]) -> tuple[int, list[str]]:
    """Deletes these unused media files (as unused_media named them) and forgets them in the database.
    Returns (deleted, errors)."""
    directory = Path(directory)
    root = collection_root(directory)
    deleted, errors, gone = 0, [], []
    for path in paths:
        if not _in_media_folder(path):  # never anything outside the media folders
            continue
        try:
            (directory / path).unlink()
            deleted += 1
            gone.append(path)
        except FileNotFoundError:
            gone.append(path)
        except OSError as error:
            errors.append(f"{path}: {error}")
    if root is not None and gone:
        with Collection(root) as collection:
            collection.forget_media(directory.name, gone)
    return deleted, errors


# Clean up: besides the ROMs, the gamelist.xml written anew and the media nothing uses ------------

# Media folders whose files were downloaded last: of several media of a ROM in one category, theirs stays.
PREFERRED_MEDIA_FOLDERS = ("downloaded_images", "downloaded_media")


@dataclass
class DuplicateMedia:
    """Several media of one ROM in one category (two wheels, say): one stays, the others go."""

    files: list = field(default_factory=list)  # [(path, size)] of the files to delete, used nowhere else
    links: list = field(default_factory=list)  # [(rom, category, path)] that go from the database
    in_gamelist: bool = False  # a link that goes came from the gamelist.xml: it is written anew

    def size(self) -> int:
        return sum(size or 0 for _path, size in self.files)


def _preferred_medium(path: str) -> bool:
    return any(part.casefold() in PREFERRED_MEDIA_FOLDERS for part in PurePosixPath(path).parts[:-1])


def duplicate_media(directory: Path) -> DuplicateMedia:
    """Of the media of one ROM in one category, the one in downloaded_images (or downloaded_media) stays,
    being downloaded last; otherwise, or among several there, the one read first. Categories stay apart:
    a box and a boxart are no duplicates. A file another ROM or category keeps is not deleted, only its
    link here goes; files outside the media folders are left alone."""
    directory = Path(directory)
    root = collection_root(directory)
    duplicates = DuplicateMedia()
    if root is None:
        return duplicates
    with Collection(root) as collection:
        platform_id = collection._platform_id(directory.name, create=False)
        if platform_id is None:
            return duplicates
        rows = collection._db.execute("SELECT rom, category, path, origin, size FROM media WHERE platform_id = ? "
                                      "AND rom IS NOT NULL ORDER BY rowid", (platform_id,)).fetchall()
    groups: dict = {}
    for rom, category, path, origin, size in rows:
        groups.setdefault((rom, category), []).append((path, origin, size))
    kept, sizes = set(), {}
    for (rom, category), items in groups.items():
        keep = min(range(len(items)), key=lambda index: (not _preferred_medium(items[index][0]), index))
        for index, (path, origin, size) in enumerate(items):
            sizes[path] = size
            if index == keep or not _in_media_folder(path):
                kept.add(path)
                continue
            duplicates.links.append((rom, category, path))
            duplicates.in_gamelist = duplicates.in_gamelist or origin == "gamelist"
    gone = sorted({path for _rom, _category, path in duplicates.links} - kept)
    for path in gone:
        size = sizes.get(path)
        if size is None:
            try:
                size = (directory / path).stat().st_size
            except OSError:
                size = None
        duplicates.files.append((path, size))
    return duplicates


def delete_duplicate_media(directory: Path, duplicates: DuplicateMedia) -> tuple[int, list[str]]:
    """Deletes the duplicate media files and drops their links from the database. Returns (deleted, errors)."""
    directory = Path(directory)
    root = collection_root(directory)
    if root is None or not duplicates.links:
        return 0, []
    deleted, errors, failed = 0, [], set()
    for path, _size in duplicates.files:
        if not _in_media_folder(path):  # never anything outside the media folders
            continue
        try:
            (directory / path).unlink()
            deleted += 1
        except FileNotFoundError:
            pass
        except OSError as error:
            errors.append(f"{path}: {error}")
            failed.add(path)
    with Collection(root) as collection:
        platform_id = collection._platform_id(directory.name, create=False)
        with collection._db:
            collection._db.executemany(
                "DELETE FROM media WHERE platform_id = ? AND rom = ? AND category = ? AND path = ?",
                [(platform_id, rom, category, path) for rom, category, path in duplicates.links if path not in failed])
            collection._db.executemany("DELETE FROM media WHERE platform_id = ? AND path = ?",
                                       [(platform_id, path) for path, _size in duplicates.files
                                        if path not in failed])
    return deleted, errors

@dataclass
class Tidying:
    """What the cleanup can do in one platform besides deleting ROMs, counted before it starts."""

    directory: Path
    gamelist: int = 0  # entries a gamelist.xml written anew holds; 0: nothing to write anew
    media: list = field(default_factory=list)  # [(path, size)] of the media nothing uses now, and duplicates
    problem: str | None = None  # why the media cannot be counted (an unreadable gamelist.xml, say)
    duplicates: int = 0  # of the media: further files of a ROM in one category

    def media_size(self) -> int:
        return sum(size or 0 for _path, size in self.media)


def tidying_of(directory: Path, changes_roms: bool) -> Tidying:
    """Counts the two further steps of the cleanup. The gamelist.xml is written anew where it would name
    files that are gone: ROMs the cleanup deletes or renames, or entries whose file is missing already
    (Metadata: orphaned). Media: those no ROM is named like and no gamelist.xml links."""
    from workbench_gamelist import find_gamelist, read_gamelist

    directory = Path(directory)
    tidying = Tidying(directory)
    root = collection_root(directory)
    if root is None:
        return tidying
    duplicates = DuplicateMedia()
    try:
        unused = unused_media(directory)  # reads a changed gamelist.xml first
        duplicates = duplicate_media(directory)
        tidying.media = unused + [item for item in duplicates.files if item not in unused]
        tidying.duplicates = len(duplicates.files)
    except (OSError, ValueError) as error:
        tidying.problem = str(error)
    path = find_gamelist(directory)
    if path is not None:
        # Read now, not from the last import: a ROM deleted since then is not yet among its problems.
        read = read_gamelist(path, directory, [rom.name for rom in rom_files(directory)])
        orphaned = [problem for problem in read.problems if problem.kind != "xml_error"]
        if not read.unreadable and (changes_roms or orphaned or duplicates.in_gamelist):
            tidying.gamelist = writable_entries(directory)
    return tidying


def tidy(directory: Path, gamelist: bool, media: bool, step=None) -> tuple[int, int, list[str]]:
    """After the ROMs: deletes duplicate media, writes the gamelist.xml anew, then deletes the media
    nothing uses. In this order: an old gamelist.xml still links the media of deleted games, so they
    would not count as unused, and it must not link the duplicates deleted (it is written anew for them
    even if not chosen). The media are looked for again, after the ROMs; those of deleted ROMs are gone
    already. step(stage) names each step as it begins ("duplicates", "gamelist", "media").
    Returns (entries written, media deleted, errors)."""
    from workbench_gamelist import find_gamelist

    directory = Path(directory)
    written, deleted, errors = 0, 0, []
    if media:
        if step:
            step("duplicates")
        try:
            duplicates = duplicate_media(directory)
            deleted, problems = delete_duplicate_media(directory, duplicates)
            errors.extend(f"{directory.name}: {problem}" for problem in problems)
            if duplicates.in_gamelist and find_gamelist(directory) is not None:
                gamelist = True
        except (OSError, ValueError) as error:
            errors.append(f"{directory.name}: {error}")
    if gamelist:
        if step:
            step("gamelist")
        try:
            written, _backup = write_gamelist(directory)
        except (OSError, ValueError) as error:
            errors.append(f"{directory.name}: gamelist.xml: {error}")
    if media:
        if step:
            step("media")
        try:
            unused = unused_media(directory)
        except (OSError, ValueError) as error:
            errors.append(f"{directory.name}: {error}")
        else:
            removed, problems = delete_unused_media(directory, [path for path, _size in unused])
            deleted += removed
            errors.extend(problems)
    return written, deleted, errors


def media_lines(tidyings: list[Tidying]) -> list[str]:
    """For the question: which media the third step deletes, and why some could not be counted."""
    from translations import tr

    lines = []
    if any(tidying.media for tidying in tidyings):
        lines.append(tr("media.unused_why"))
    duplicates = sum(tidying.duplicates for tidying in tidyings)
    if duplicates:
        lines.append(tr("cleanup.duplicates_why", count=duplicates))
    lines.extend(tr("cleanup.media_not_counted", problem=tidying.problem) for tidying in tidyings if tidying.problem)
    return lines


# Where the progress bar stands within one platform when a step begins: the ROMs fill the first 60 %.
_STAGE_SHARE = {"roms": (0.0, 0.6), "duplicates": (0.6, 0.65), "gamelist": (0.65, 0.7), "media": (0.7, 1.0)}


def cleanup_progress(platform: str, number: int, count: int, stage: str, done: int = 0,
                     total: int = 0) -> tuple[str, int, int]:
    """The line and the bar while cleaning up: (text, value, maximum). The bar runs over all platforms
    once, not per platform, and moves on with every step, also where no ROM goes."""
    from translations import tr

    start, end = _STAGE_SHARE[stage]
    stage = "media" if stage == "duplicates" else stage  # the same words: both look for media
    share = start + (end - start) * (done / total if total else 0)
    value = round(((number - 1) + share) * 100)
    if stage == "roms":
        text = tr("cleanup_all.progress", platform=platform, number=number, count=count, done=done, total=total)
    else:
        text = tr(f"cleanup_all.progress_{stage}", platform=platform, number=number, count=count)
    if count == 1:  # one platform: no "1 of 1"
        text = tr(f"cleanup.progress_{stage}", platform=platform, done=done, total=total)
    return text, value, count * 100


def tidying_lines(gamelists: int, media: int) -> list[str]:
    """For the message after the cleanup: what the two further steps did."""
    from translations import tr

    lines = []
    if gamelists:
        lines.append(tr("cleanup.gamelists_written", count=gamelists))
    if media:
        lines.append(tr("cleanup.media_deleted", count=media))
    return lines


def cleanup_choices(files: int, size: int, tidyings: list[Tidying], roms: bool | None = None) -> list[tuple[str, bool]]:
    """The three steps of the cleanup with what each would do: (text, possible). A step without work
    cannot be chosen. roms: whether there is ROM work (renames without deletions count too)."""
    from translations import tr

    platforms = [tidying for tidying in tidyings if tidying.gamelist]
    entries = sum(tidying.gamelist for tidying in platforms)
    media = sum(len(tidying.media) for tidying in tidyings)
    media_size = sum(tidying.media_size() for tidying in tidyings)
    many = len(tidyings) > 1
    return [
        (tr("cleanup.choice_roms", count=files, size=f"{size / 1024 / 1024:.1f}"), files > 0 if roms is None else roms),
        (tr("cleanup.choice_gamelists" if many else "cleanup.choice_gamelist", count=len(platforms), entries=entries),
         bool(platforms)),
        (tr("cleanup.choice_media", count=media, size=f"{media_size / 1024 / 1024:.1f}"), media > 0),
    ]


def media_heirs(results, gone) -> dict[str, list[str]]:
    """Deleted ROM -> the remaining files of its game (best first), which may take over its media.

    Taken before deleting and renaming: the names are those of the database.
    """
    from rom_cleanup_workbench import save_file_stem

    gone = set(gone)
    heirs = {}
    for result in results:
        kept = [entry.path.name for entry in result.keep
                if save_file_stem(entry.path) is None and entry.path.name not in gone]
        if not kept:
            continue
        for entry in result.keep + result.marked:
            if entry.path.name in gone:
                heirs[entry.path.name] = kept
    return heirs


def media_to_delete(root: Path, directory: Path, names: list[str], results=None) -> list[str]:
    """For the question before deleting: the media that go with these ROMs (and no other file of their game takes over)."""
    with Collection(root) as collection:
        return collection.media_only_of(Path(directory).name, names, media_heirs(results or [], names))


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


def is_collection(folder: Path) -> bool:
    """A roms folder: it has a game repository or an old database, or it holds no ROM files itself
    (side files such as info.txt do not count) but platform folders."""
    folder = Path(folder)
    if repository_of(folder) is not None or old_database(folder) is not None:
        return True
    if is_repository(folder):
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

    @property
    def shown_system(self) -> str | None:
        """The system to show after the folder's name: only where it differs from that name."""
        if self.system is None or self.system == self.folder.strip().casefold():
            return None
        return self.system

    @property
    def complete(self) -> int | None:
        """Metadata complete: the points of all games of the points they could have, in percent (rounded
        down, 100 only if every game has everything)."""
        return percent(self.info_points, None if self.games is None else self.games * METADATA_TOTAL)

    @property
    def orphaned(self) -> int | None:
        """Metadata orphaned: what the last gamelist.xml import did not take over."""
        return self.gamelist_problems


def percent(part: int | None, whole: int | None) -> int | None:
    """part of whole in percent, rounded down (100 only if all); None without a whole."""
    if part is None or not whole:
        return None
    return part * 100 // whole


def overview_totals(rows, columns) -> list:
    """The overview's total line: sums, and for complete the share of all games with information."""
    totals = []
    for column in columns:
        if column == "complete":
            counted = [row for row in rows if row.info_points is not None and row.games]
            totals.append(percent(sum(row.info_points for row in counted),
                                  sum(row.games for row in counted) * METADATA_TOTAL))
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
        family = family_of(directory.name for directory in folders)
        return [_overview_row(collection, directory, config, *stamp, family=family)
                for directory, stamp in zip(folders, stamps)]


def family_of(names) -> str:
    from workbench_platforms import family_of as family

    return family(names)


def _set_system(collection: "Collection", row: OverviewRow, family: str | None) -> OverviewRow:
    """Gives the row the system its folder holds: as assigned by hand, else recognized by its name within
    the family of the collection (stock firmware or EmulationStation). Folders without games have none."""
    from workbench_platforms import system_of

    if row.has_games:
        assigned = collection.assigned_system(row.folder)
        if family is None:
            family = family_of(directory.name for directory in collection.platform_folders())
        row.system_by_hand = assigned is not None
        row.system = assigned or system_of(row.folder, family)
    return row


def _overview_row(collection: "Collection", directory: Path, config: Config, stamps: dict | None = None,
                  gamelist_stamp=_UNREAD, family: str | None = None) -> OverviewRow:
    """One platform's row; numbers computed with other settings are computed again (no scan). family: that
    of the collection's folder names (see workbench_platforms.family_of), found out if not given."""
    return _set_system(collection, _numbers_row(collection, directory, config, stamps, gamelist_stamp), family)


def _numbers_row(collection: "Collection", directory: Path, config: Config, stamps: dict | None,
                 gamelist_stamp) -> OverviewRow:
    name = directory.name
    if collection.is_no_games(name):
        return OverviewRow(name, NO_GAMES, has_own_config=collection.own_config(name) is not None, has_games=False)
    if stamps is None:
        stamps = _stamps(directory)
    state = collection.state(directory, stamps, gamelist_stamp)
    row = collection.platform(name)
    effective = with_own_settings(config, collection.own_config(name))
    key = summary_key(collection, name, effective)
    if state != NOT_SCANNED and row.summary_key != key:
        results = decide(directory, collection.load_facts(name), effective)
        info = collection.game_info(name)
        prefer_known_twin(results, info)
        apply_played(results, info, effective.prefer_played)
        collection.update_checksums(name, known_checksums(results))
        collection.save_summary(name, *summary_of(results, collection.metadata_points(name)), key=key)
        row = collection.platform(name)
    record = collection.gamelist_record(name)
    return OverviewRow(name, state, row.files, row.games, row.marked,
                       row.last_scan, row.has_own_config, has_game_files(stamps),
                       None if state == NOT_SCANNED else collection.info_count(name),
                       None if record is None else len(record["problems"]), row.removed,
                       None if state == NOT_SCANNED else row.info_points)


def has_game_files(names) -> bool:
    """At least one file that is no side file such as info.txt, a picture or a PDF."""
    return any(Path(name).suffix.casefold() not in SIDE_FILE_EXTENSIONS for name in names)


class ScanCancelled(Exception):
    """Raised by a progress callback to stop a batch scan; finished platforms stay saved."""


def scan_all(root: Path, full: bool = False, progress=None, config: Config | None = None,
             finished_row=None) -> list[tuple[str, int, int]]:
    """Scans every platform folder one after the other and saves each at once.

    progress(platform, number, count, done, total) reports the state; it may raise ScanCancelled.
    With a configuration, finished_row(OverviewRow) gets each platform's numbers as soon as it is done.
    Returns (platform, files, files read) for every finished platform. Never deletes anything.
    """
    finished = []
    with Collection(root) as collection:
        folders = [directory for directory in collection.platform_folders()
                   if not collection.is_no_games(directory.name)]
        for number, directory in enumerate(folders, 1):
            def report(done, total, directory=directory, number=number):
                if progress:
                    progress(directory.name, number, len(folders), done, total)

            read = scan_platform(collection, directory, report, full=full)
            finished.append((directory.name, collection.platform(directory.name).files or 0, read))
            if config is not None:
                row = _overview_row(collection, directory, config)
                if finished_row is not None:
                    finished_row(row)
    return finished


# F12 in the overview: the cleanup of every platform ------------------------------------------

@dataclass
class CleanupPlan:
    """What F12 in the overview would do: the platforms with work, and those it leaves alone."""

    platforms: list  # [(platform folder, Review)], each with something to delete or rename
    changed: list[str]  # changed since the last scan: decided on old facts, so left alone
    not_scanned: list[str]
    tidyings: list = field(default_factory=list)  # [Tidying] of every platform decided, with work or not

    def has_work(self) -> bool:
        return bool(self.platforms) or any(tidying.gamelist or tidying.media for tidying in self.tidyings)

    def choices(self) -> list[tuple[str, bool]]:
        from rom_cleanup_workbench import _total_size

        files = self.files()
        return cleanup_choices(len(files), _total_size(files), self.tidyings, roms=bool(self.platforms))

    def files(self) -> list[Path]:
        from rom_cleanup_workbench import marked_paths

        return [path for _directory, review in self.platforms for path in marked_paths(review.results)]

    def message(self) -> str:
        """The question before the cleanup: what is deleted and renamed, and what is left alone."""
        from rom_cleanup_workbench import _total_size, rename_plan
        from translations import tr

        files = self.files()
        if not self.platforms:
            return "\n\n".join([tr("cleanup_all.no_roms")] + media_lines(self.tidyings) + self.left_alone())
        renames = sum(len(rename_plan(review.results)[0]) for _directory, review in self.platforms)
        problems = sum(1 for _directory, review in self.platforms for result in review.results
                       if result.problems and result.marked)
        moved = sum(review.moved_count() for _directory, review in self.platforms)
        names = ", ".join(directory.name for directory, _review in self.platforms)
        lines = [tr("cleanup_all.question", platforms=len(self.platforms), names=names, count=len(files),
                    size=f"{_total_size(files) / 1024 / 1024:.1f}"),
                 tr("confirm.no_recycle_bin" if os.name == "nt" else "confirm.no_trash")]
        if renames:
            lines.append(tr("cleanup_all.renames", count=renames))
        if problems:
            lines.append(tr("cleanup_all.problems", count=problems))
        if moved:
            lines.append(tr("confirm.moved", count=moved))
        return "\n\n".join(lines + media_lines(self.tidyings) + self.left_alone())

    def left_alone(self) -> list[str]:
        """The platforms F12 in the overview does not touch, and why."""
        from translations import tr

        lines = []
        if self.changed:
            lines.append(tr("cleanup_all.changed", names=", ".join(self.changed)))
        if self.not_scanned:
            lines.append(tr("cleanup_all.not_scanned", names=", ".join(self.not_scanned)))
        return lines


def cleanup_plan(root: Path, config: Config, progress=None) -> CleanupPlan:
    """Decides every scanned platform from the database, with its own settings and the changes by hand.

    A platform changed since its last scan is left alone (a scan would drop the changes by hand, and
    the old facts may not match the folder); so is one never scanned. Confirmed save files count as
    in the list; suspected ones stay, as always, and are not confirmed here.
    """
    from rom_cleanup_workbench import Review

    with Collection(root) as collection:
        folders = [directory for directory in collection.platform_folders()
                   if not collection.is_no_games(directory.name)]
        states = {directory.name: collection.state(directory, _stamps(directory)) for directory in folders}
        settings = {directory.name: with_own_settings(config, collection.own_config(directory.name))
                    for directory in folders}
    plan = CleanupPlan([], [], [])
    for number, directory in enumerate(folders, 1):
        if progress:
            progress(directory.name, number, len(folders))
        state = states[directory.name]
        if state == NOT_SCANNED:
            plan.not_scanned.append(directory.name)
            continue
        if state == CHANGED:
            plan.changed.append(directory.name)
            continue
        effective = settings[directory.name]
        results = open_platform(root, directory, effective)
        review = Review(results, effective, collection_root=root, directory=directory)
        review.confirm_save_files(confirmed_saves_of(root, directory, {}))
        plan.tidyings.append(tidying_of(directory, review.has_work()))
        if review.has_work():
            plan.platforms.append((directory, review))
    return plan


@dataclass
class CleanupOutcome:
    deleted: int = 0
    renamed: int = 0
    media_deleted: int = 0
    media_renamed: int = 0
    errors: list | None = None
    gamelists: int = 0  # gamelist.xml files written anew
    unused_media: int = 0  # media nothing used, deleted

    def message(self) -> str:
        from translations import tr

        text = tr("terminal.deleted", count=self.deleted)
        for key, count in (("terminal.renamed", self.renamed), ("terminal.media_deleted", self.media_deleted),
                           ("terminal.media_renamed", self.media_renamed)):
            if count:
                text += "\n" + tr(key, count=count)
        return "\n".join([text] + tidying_lines(self.gamelists, self.unused_media))


def run_cleanup(plan: CleanupPlan, progress=None, roms: bool = True, gamelists: bool = True,
                media: bool = True) -> CleanupOutcome:
    """Carries out the chosen steps platform by platform, as F12 does in each; never stops at an error.
    In each platform: the ROMs, then the gamelist.xml, then the media nothing uses.

    progress(platform, number, count, stage, done, total) reports each step ("roms", "gamelist",
    "media") and, while deleting, the files done; see cleanup_progress.
    """
    outcome = CleanupOutcome(errors=[])
    reviews = {directory: review for directory, review in plan.platforms} if roms else {}
    steps = [tidying for tidying in plan.tidyings
             if tidying.directory in reviews or (gamelists and tidying.gamelist) or (media and tidying.media)]
    for number, tidying in enumerate(steps, 1):
        directory = tidying.directory

        def report(done, total, directory=directory, number=number):
            if progress:
                progress(directory.name, number, len(steps), "roms", done, total)

        def step(stage, directory=directory, number=number):
            if progress:
                progress(directory.name, number, len(steps), stage, 0, 0)

        review = reviews.get(directory)
        if review is not None:
            try:
                deleted, errors = review.delete(report)
            except Exception as error:  # one platform must not stop the others
                deleted, errors = 0, [str(error) or type(error).__name__]
            outcome.deleted += deleted
            outcome.renamed += getattr(review, "renamed", 0)
            outcome.media_deleted += getattr(review, "media_deleted", 0)
            outcome.media_renamed += getattr(review, "media_renamed", 0)
            outcome.errors.extend(f"{directory.name}: {error}" for error in errors)
        written, removed, errors = tidy(directory, gamelists and bool(tidying.gamelist), media, step)
        outcome.gamelists += bool(written)
        outcome.unused_media += removed
        outcome.errors.extend(errors)
    return outcome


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


@dataclass
class MergePlan:
    """What merging source into target does; problem is set when it cannot be done now."""

    root: Path
    source: Path
    target: Path
    moves: list  # [(path in source, path in target)], relative with "/"
    duplicates: list  # paths in source whose file the target holds with the same content: deleted
    renamed: list  # the moves whose name gets "[source]": same name, other content
    kept_gamelists: list  # the moves of the source's gamelist files, kept as .bak in the target
    has_own_settings: bool = False
    problem: str | None = None

    def message(self) -> str:
        from translations import tr

        source, target = self.source.name, self.target.name
        lines = [tr("merge.question", source=source, target=target, count=len(self.moves))]
        if self.duplicates:
            lines.append(tr("merge.duplicates", count=len(self.duplicates), target=target, source=source))
        if self.renamed:
            example = f"{PurePosixPath(self.renamed[0][0]).name} \u2192 {PurePosixPath(self.renamed[0][1]).name}"
            lines.append(tr("merge.renamed", count=len(self.renamed), source=source, example=example))
        for _old, new in self.kept_gamelists:
            lines.append(tr("merge.gamelist", source=source, name=new))
        if self.has_own_settings:
            lines.append(tr("merge.own_settings", source=source, target=target))
        lines.append(tr("merge.no_undo"))
        return "\n\n".join(lines)


def merge_plan(root: Path, source: Path, target: Path, progress=None) -> MergePlan:
    """Plans merging the platform folder source into target; reads, but changes nothing.

    progress(done, total) counts the source's files; comparing same-named files may take a while.

    Both must be scanned and current. A file of the same name and content in the target makes the
    source's copy superfluous; with other content the source's file gets "[source]" in its name. The
    source's gamelist files are kept as .bak; their information is in the database already.
    """
    from translations import tr

    root, source, target = Path(root), Path(source), Path(target)
    plan = MergePlan(root, source, target, [], [], [], [])
    if source == target:
        plan.problem = tr("merge.same", source=source.name)
        return plan
    with Collection(root) as collection:
        for directory in (source, target):
            state = collection.state(directory, _stamps(directory))
            if state != CURRENT:
                plan.problem = tr("merge.not_current", platform=directory.name,
                                  state=tr(f"overview.state.{state}"))
                return plan
        plan.has_own_settings = collection.own_config(source.name) is not None
    planned: set[str] = set()

    def taken(relative: str) -> bool:
        return relative.casefold() in planned or (target / relative).exists()

    files = [(Path(folder) / name).relative_to(source).as_posix()
             for folder, _dirs, names in os.walk(source) for name in sorted(names)]
    if progress:
        progress(0, len(files))
    for done, relative in enumerate(files, 1):
        if progress:
            progress(done, len(files))
        name = PurePosixPath(relative).name
        destination = relative
        if "/" not in relative and name.casefold().startswith("gamelist"):
            destination = f"{name}.{source.name}.bak"
            number = 2
            while taken(destination):
                destination = f"{name}.{source.name}.{number}.bak"
                number += 1
            plan.kept_gamelists.append((relative, destination))
        elif taken(relative):
            if name.startswith(".") or _same_content(source / relative, target / relative):
                plan.duplicates.append(relative)  # hidden files such as .DS_Store are system clutter
                continue
            destination = _with_suffix_tag(relative, source.name, taken)
            plan.renamed.append((relative, destination))
        planned.add(destination.casefold())
        plan.moves.append((relative, destination))
    return plan


@dataclass
class MergeOutcome:
    moved: int = 0
    deleted: int = 0
    renamed: int = 0
    errors: list | None = None
    source_removed: bool = False

    def message(self, source: str, target: str) -> str:
        from translations import tr

        text = tr("merge.done", source=source, target=target, moved=self.moved, deleted=self.deleted,
                  renamed=self.renamed)
        if self.errors:
            text += "\n\n" + tr("merge.left", source=source, errors="\n".join(self.errors[:20]))
        return text


def run_merge(plan: MergePlan, progress=None) -> MergeOutcome:
    """Moves the files, deletes the superfluous copies, then moves the database entries in one transaction.

    A file that cannot be moved stays in the source with its entries, and so does the source folder;
    the others are merged. progress(done, total) reports the files.
    """
    import shutil

    source, target = plan.source, plan.target
    outcome = MergeOutcome(errors=[])
    moved: dict[str, str] = {}
    dropped: set[str] = set()
    total = len(plan.moves) + len(plan.duplicates)
    renamed = {old for old, _new in plan.renamed}
    for done, (old, new) in enumerate(plan.moves, 1):
        try:
            (target / new).parent.mkdir(parents=True, exist_ok=True)
            if (target / new).exists():
                raise FileExistsError(new)
            shutil.move(str(source / old), str(target / new))
            moved[old] = new
            outcome.moved += 1
            outcome.renamed += old in renamed
        except OSError as error:
            outcome.errors.append(f"{old}: {error}")
        if progress:
            progress(done, total)
    for done, old in enumerate(plan.duplicates, len(plan.moves) + 1):
        try:
            (source / old).unlink()
            dropped.add(old)
            outcome.deleted += 1
        except OSError as error:
            outcome.errors.append(f"{old}: {error}")
        if progress:
            progress(done, total)
    for folder, _dirs, _names in sorted(os.walk(source), key=lambda item: -len(item[0])):
        try:
            Path(folder).rmdir()  # only empty folders go
        except OSError:
            pass
    outcome.source_removed = not source.exists()
    gamelists = {old for old, _new in plan.kept_gamelists}
    with Collection(plan.root) as collection:
        collection.merge_platform(source.name, target.name,
                                  {old: new for old, new in moved.items() if old not in gamelists},
                                  dropped, remove_source=outcome.source_removed)
    return outcome


# Renaming a platform -----------------------------------------------------------------------------

_NOT_IN_NAMES = set('<>:"/\\|?*')


@dataclass
class RenamePlan:
    """What renaming a platform folder does; problem is set when it cannot be done."""

    root: Path
    old: str
    new: str
    frontend_moves: list  # [(folder, new folder)] of the frontends outside the collection
    problem: str | None = None

    def message(self) -> str:
        from translations import tr

        lines = [tr("rename.question", old=self.old, new=self.new)]
        if self.frontend_moves:
            lines.append(tr("rename.frontend", folders="\n".join(str(old) for old, _new in self.frontend_moves)))
        lines.append(tr("rename.frontend_note"))
        return "\n\n".join(lines)


def _same_folder(first: Path, second: Path) -> bool:
    """The same folder, also when only the case differs on a system that ignores case."""
    try:
        return first.exists() and second.exists() and os.path.samefile(first, second)
    except OSError:
        return False


def rename_plan(root: Path, old: str, new: str) -> RenamePlan:
    """Plans renaming the platform folder old to new; reads, but changes nothing."""
    from translations import tr
    from workbench_gamelist import frontend_bases

    root = Path(root)
    new = (new or "").strip()
    plan = RenamePlan(root, old, new, [])
    source, target = root / old, root / new
    if not new:
        plan.problem = tr("rename.empty")
    elif new == old:
        plan.problem = tr("rename.same", old=old)
    elif (any(char in _NOT_IN_NAMES or ord(char) < 32 for char in new) or new in (".", "..")
          or new.endswith((".", " "))):
        plan.problem = tr("rename.invalid", new=new)
    elif new.startswith(".") or new.casefold().startswith("gamelist") or new == DATABASE_FOLDER:
        plan.problem = tr("rename.reserved", new=new)
    elif not source.is_dir():
        plan.problem = tr("rename.missing", old=old)
    elif target.exists() and not _same_folder(source, target):
        plan.problem = tr("rename.exists", new=new, merge=tr("overview.merge"))
    if plan.problem:
        return plan
    for base in frontend_bases():
        before, after = base / old, base / new
        if not before.is_dir():
            continue
        if after.exists() and not _same_folder(before, after):
            plan.problem = tr("rename.frontend_exists", folder=str(after))
            return plan
        plan.frontend_moves.append((before, after))
    return plan


@dataclass
class RenameOutcome:
    errors: list | None = None
    media_changed: int = 0
    gamelist_names_old: bool = False  # the gamelist.xml still names the old folder: write it anew

    def message(self, old: str, new: str) -> str:
        from translations import tr

        text = tr("rename.done", old=old, new=new)
        if self.errors:
            text += "\n\n" + tr("rename.left", errors="\n".join(self.errors))
        return text


def run_rename(plan: RenamePlan) -> RenameOutcome:
    """Renames the folder, then the frontends' folders of the platform, then its database entries.

    OSError if the platform folder itself cannot be renamed (a file of it is open, say); nothing has
    changed then. A frontend folder that cannot be renamed is reported and keeps its name.
    """
    from workbench_gamelist import find_gamelist

    root, old, new = plan.root, plan.old, plan.new
    os.rename(root / old, root / new)
    outcome = RenameOutcome(errors=[])
    prefixes = [((root / old).as_posix(), (root / new).as_posix()), (f"%ROMPATH%/{old}", f"%ROMPATH%/{new}")]
    home = Path.home()
    for before, after in plan.frontend_moves:
        try:
            os.rename(before, after)
        except OSError as error:
            outcome.errors.append(f"{before}: {error}")
            continue
        prefixes.append((before.as_posix(), after.as_posix()))
        try:
            prefixes.append(("~/" + before.relative_to(home).as_posix(), "~/" + after.relative_to(home).as_posix()))
        except ValueError:
            pass  # not below the home folder: only the full path names it
    with Collection(root) as collection:
        outcome.media_changed = collection.rename_platform(old, new, prefixes)
    gamelist = find_gamelist(root / new)
    if gamelist is not None:
        try:
            text = gamelist.read_text(encoding="utf-8", errors="replace").replace("\\", "/").casefold()
        except OSError:
            text = ""
        outcome.gamelist_names_old = any(before.casefold() + "/" in text for before, _after in prefixes)
    return outcome


# Normalizing: the platform folders onto the standard names ------------------------------------------


@dataclass
class NormalizeStep:
    """One folder to bring onto its system's standard name: renamed, or merged into the folder that has
    the name already (merge: a folder of that name exists, or another step of the plan creates it)."""

    folder: str
    system: str
    merge: bool
    target: str  # the folder that receives it: the standard name or the existing folder of that name


@dataclass
class NormalizePlan:
    """What Normalize... would do: steps in the order shown; skipped: (folder, reason) left as they are."""

    root: Path
    steps: list
    skipped: list

    def choices(self) -> list[tuple[str, bool]]:
        """The check boxes of the question: one per step, all possible."""
        from translations import tr

        return [(tr("normalize.merge_step" if step.merge else "normalize.rename_step", folder=step.folder,
                    target=step.target), True) for step in self.steps]

    def message(self) -> str:
        from translations import tr

        lines = [tr("normalize.question", count=len(self.steps))]
        if self.skipped:
            lines.append(tr("normalize.skipped", folders="\n".join(f"{folder}: {reason}"
                                                                   for folder, reason in self.skipped)))
        lines.append(tr("normalize.rules"))
        return "\n\n".join(lines)


def normalize_plan(root: Path, config: Config) -> NormalizePlan:
    """Plans bringing every platform folder onto the standard name of its system; reads, changes nothing.

    A folder whose name differs from its system's standard name is renamed to it; if a folder of that name
    exists already (also one only differing in case), or an earlier step renames one to it, it is merged
    into that. Only scanned and current platforms take part, and the folder they go into must be current
    too; the others are named as skipped. Variants (snesh) are systems of their own: they stay.
    """
    from translations import tr

    root = Path(root)
    rows = overview(root, config)
    on_disk = {row.folder.casefold(): row for row in rows}
    plan = NormalizePlan(root, [], [])
    created: dict[str, str] = {}  # standard name (casefolded) -> the step's folder that renames to it
    for row in sorted(rows, key=lambda row: row.folder.casefold()):
        system = row.system
        if not row.has_games or row.state == NO_GAMES or system is None or row.folder == system:
            continue
        if row.state != CURRENT:
            plan.skipped.append((row.folder, tr("normalize.not_current", state=tr(f"overview.state.{row.state}"))))
            continue
        holder = on_disk.get(system.casefold())
        if holder is not None and holder.folder != row.folder:
            if holder.state != CURRENT:
                plan.skipped.append((row.folder, tr("normalize.target_not_current", target=holder.folder,
                                                    state=tr(f"overview.state.{holder.state}"))))
                continue
            plan.steps.append(NormalizeStep(row.folder, system, True, holder.folder))
        elif system.casefold() in created:
            plan.steps.append(NormalizeStep(row.folder, system, True, system))
        else:
            problem = rename_plan(root, row.folder, system).problem
            if problem:
                plan.skipped.append((row.folder, problem))
                continue
            created[system.casefold()] = row.folder
            plan.steps.append(NormalizeStep(row.folder, system, False, system))
    return plan


@dataclass
class NormalizeOutcome:
    renamed: list  # [(old, new)]
    merged: list  # [(source, target, MergeOutcome)]
    gamelists: list  # the platforms whose gamelist.xml was written anew
    errors: list  # texts

    def message(self) -> str:
        from translations import tr

        lines = [tr("normalize.done", renamed=len(self.renamed), merged=len(self.merged))]
        lines += [f"{old} \u2192 {new}" for old, new in self.renamed]
        lines += [f"{source} \u2192 {target}: " + tr("normalize.merged", moved=merge.moved, deleted=merge.deleted,
                                                       renamed=merge.renamed)
                  for source, target, merge in self.merged]
        if self.gamelists:
            lines.append(tr("normalize.gamelists", platforms=", ".join(self.gamelists)))
        if self.errors:
            lines.append(tr("normalize.errors", errors="\n".join(self.errors[:20])))
        return "\n".join(lines)


def run_normalize(plan: NormalizePlan, chosen: list[bool] | None = None, progress=None) -> NormalizeOutcome:
    """Carries out the chosen steps: first every rename, then every merge, each as F2 and j do it.

    A rename whose target exists by now (because a step before it was left out or a folder appeared)
    becomes a merge; a merge whose target does not exist (its rename was left out) becomes a rename.
    A gamelist.xml that names the old folder, or the merged platform's, is written anew with a backup.
    progress(text, done, total) reports the steps; a step that fails is named and the others go on.
    """
    from translations import tr

    root = plan.root
    steps = [step for step, take in zip(plan.steps, chosen or [True] * len(plan.steps)) if take]
    outcome = NormalizeOutcome([], [], [], [])
    total, done = len(steps), 0
    merges = []

    def holder_of(name: str, besides: str) -> str | None:
        for directory in _platform_dirs(root):
            if directory.name.casefold() == name.casefold() and directory.name != besides:
                return directory.name
        return None

    def rewrite(folder: str) -> None:
        try:
            if writable_entries(root / folder):
                write_gamelist(root / folder)
                outcome.gamelists.append(folder)
        except (OSError, ValueError) as error:
            outcome.errors.append(f"{folder}: {error}")

    for step in steps:
        if holder_of(step.system, step.folder) is not None and not _same_folder(root / step.folder,
                                                                                 root / step.system):
            merges.append(step)
            continue
        done += 1
        if progress:
            progress(tr("normalize.renaming", folder=step.folder, target=step.system), done, total)
        rename = rename_plan(root, step.folder, step.system)
        if rename.problem:
            outcome.errors.append(f"{step.folder}: {rename.problem}")
            continue
        try:
            renamed = run_rename(rename)
        except OSError as error:
            outcome.errors.append(f"{step.folder}: {error}")
            continue
        outcome.renamed.append((step.folder, step.system))
        outcome.errors += renamed.errors or []
        if renamed.gamelist_names_old:
            rewrite(step.system)
    for step in merges:
        done += 1
        target = holder_of(step.system, step.folder)
        if progress:
            progress(tr("normalize.merging", folder=step.folder, target=target), done, total)
        merge = merge_plan(root, root / step.folder, root / target)
        if merge.problem:
            outcome.errors.append(f"{step.folder}: {merge.problem}")
            continue
        merged = run_merge(merge)
        outcome.merged.append((step.folder, target, merged))
        outcome.errors += merged.errors or []
        if merge.kept_gamelists:  # the information of both is in the database: one gamelist.xml for the target
            rewrite(target)
    return outcome


def _platform_dirs(root: Path) -> list[Path]:
    with Collection(root) as collection:
        return collection.platform_folders()


def confirmed_saves_of(root: Path, directory: Path, from_settings: dict[str, int]) -> dict[str, int]:
    """The confirmed files of a platform, keyed as save_file_key does.

    Files confirmed before the collection existed (in the settings file) are taken over once.
    """
    from rom_cleanup_workbench import save_file_key

    directory = Path(directory)
    own = os.path.normcase(os.path.abspath(directory))
    older = {Path(key).name: size for key, size in from_settings.items()
             if os.path.normcase(os.path.dirname(key)) == own}
    with Collection(root) as collection:
        known = collection.confirmed(directory.name)
        new = {name: size for name, size in older.items() if name not in known}
        if new:
            collection.add_confirmed(directory.name, new)
            known.update(new)
    return {save_file_key(directory / name): size for name, size in known.items()}


def add_confirmed_saves_to(root: Path, directory: Path, files: dict[str, int]) -> None:
    """Remembers confirmed files (keyed as save_file_key does) in the platform's database."""
    with Collection(root) as collection:
        collection.add_confirmed(Path(directory).name, {Path(key).name: size for key, size in files.items()})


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
        return with_own_settings(config, collection.own_config(Path(directory).name))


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
    directory = Path(directory)
    root = collection_root(directory)
    if root is None:
        return directory.name
    with Collection(root) as collection:
        own = collection.own_config(directory.name) is not None
    return directory.name + (" *" if own else "")


def sort_rows(rows: list, column: str, descending: bool) -> list:
    """The overview's rows in the chosen order; rows without numbers (never scanned) always come last."""
    if column == "platform":
        return sorted(rows, key=lambda row: row.folder.casefold(), reverse=descending)
    known = [row for row in rows if getattr(row, column) is not None]
    unknown = [row for row in rows if getattr(row, column) is None]
    known.sort(key=lambda row: (getattr(row, column), row.folder.casefold()), reverse=descending)
    return known + sorted(unknown, key=lambda row: row.folder.casefold())


def toggle_no_games(root: Path, folder: str, config: Config) -> OverviewRow:
    """Key n in the overview: switches "no games" for a folder; returns its new row."""
    with Collection(root) as collection:
        collection.set_no_games(folder, not collection.is_no_games(folder))
        return _overview_row(collection, Path(root) / folder, config)


# Stage 3: the game view, "no game" by hand and the report ------------------------------------------

def load_game_info(directory: Path | None) -> dict[str, dict]:
    """rom -> what the database knows about it; empty for a folder on its own."""
    if directory is None:
        return {}
    directory = Path(directory)
    root = collection_root(directory)
    if root is None:
        return {}
    with Collection(root) as collection:
        return collection.game_info(directory.name)


def toggle_no_game(directory: Path, roms: list[str]) -> bool | None:
    """n: the files become "no game", or games again if all of them already are. Returns the new
    state; None if the folder is no platform of a collection or no file is given."""
    directory = Path(directory)
    root = collection_root(directory)
    if root is None or not roms:
        return None
    with Collection(root) as collection:
        info = collection.game_info(directory.name)
        no_game = not all(info.get(rom, {}).get("kind") == "no_game" for rom in roms)
        for rom in roms:
            collection.set_no_game(directory.name, rom, no_game)
    return no_game


def gamelist_report(directory: Path | None) -> dict | None:
    """For g: what the last gamelist.xml did not take over, its notes, ROMs without information,
    media without a ROM and the files that are no game; None for a folder on its own."""
    if directory is None:
        return None
    directory = Path(directory)
    root = collection_root(directory)
    if root is None:
        return None
    with Collection(root) as collection:
        record = collection.gamelist_record(directory.name)
        info = collection.game_info(directory.name)
        platform_id = collection._platform_id(directory.name, create=False)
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

def writable_entries(directory: Path) -> int:
    """How many games and folders a written gamelist.xml would hold (BIOS files and no games not)."""
    return sum(1 for item in load_game_info(directory).values() if item["kind"] in ("game", "folder"))


def write_gamelist(directory: Path, when: datetime | None = None) -> tuple[int, str | None]:
    """Writes the platform's gamelist.xml from the database; only when the user asks for it.

    The file there is first copied to gamelist.xml.<date_time>.bak (the last three copies stay).
    The new file is written under another name and then put in place, so that a break never leaves
    half a gamelist.xml. Afterwards it counts as read. Returns (entries written, backup name or None).
    """
    import shutil

    from workbench_gamelist import BACKUP_RE, BACKUPS_KEPT, GAMELIST_NAME, build_gamelist

    directory = Path(directory)
    root = collection_root(directory)
    if root is None:
        from translations import tr

        raise ValueError(tr("game.only_collection"))
    name = directory.name
    with Collection(root) as collection:
        entries = [item for item in collection.game_info(name).values() if item["kind"] in ("game", "folder")]
        if not entries:
            return 0, None
        record = collection.gamelist_record(name)
        provider = (record or {}).get("provider")
        text = build_gamelist(entries, provider, name)
        # Where it was read (ES-DE or RetroPie keep it outside), else in the platform folder.
        path = Path(record["source"]) if record and record.get("source") else directory / GAMELIST_NAME
        place = path.parent
        backup = None
        if path.exists():
            backup = f"{GAMELIST_NAME}.{(when or datetime.now()).strftime('%Y-%m-%d_%H%M%S')}.bak"
            shutil.copy2(path, place / backup)
        temporary = place / (GAMELIST_NAME + ".tmp")
        temporary.write_bytes(text.encode("utf-8"))
        os.replace(temporary, path)
        backups = sorted(item for item in os.listdir(place) if BACKUP_RE.match(item))
        for old in backups[:-BACKUPS_KEPT]:
            try:
                (place / old).unlink()
            except OSError:
                pass
        stat = path.stat()
        from workbench_gamelist import SOFTWARE, WEB

        lines = [list(item) for item in (provider or [])]
        tags = [tag for tag, _text in lines]
        for tag, value in (("system", name), ("software", SOFTWARE), ("web", WEB)):
            if tag in tags:
                if tag != "system":
                    lines[tags.index(tag)][1] = value
            else:
                lines.append([tag, value])
        collection.mark_gamelist_written(name, (stat.st_size, stat.st_mtime_ns),
                                         hashlib.sha256(text.encode("utf-8")).hexdigest(), len(entries), lines)
        collection.set_gamelist_source(name, _source_of(directory, path))
    return len(entries), backup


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
        row = _overview_row(collection, Path(root) / folder, config)
    if system is None:
        return row, tr("system.recognized", platform=folder, system=row.system or tr("system.none"))
    return row, tr("system.assigned", platform=folder, system=system)


def platform_row(root: Path, folder: str, config: Config) -> OverviewRow:
    """One platform's overview row, as it is now."""
    with Collection(root) as collection:
        return _overview_row(collection, Path(root) / folder, config)


def write_all_gamelists(root: Path) -> list[tuple[str, int, str | None]]:
    """--write-gamelists: every platform with information; (platform, entries, backup) for each written."""
    written = []
    with Collection(root) as collection:
        folders = [directory for directory in collection.platform_folders() if not collection.is_no_games(directory.name)]
    for directory in folders:
        count, backup = write_gamelist(directory)
        if count:
            written.append((directory.name, count, backup))
    return written


# Stage 6: editing the game information ------------------------------------------------------------

def edit_game(directory: Path, rom: str, form: dict) -> list[str]:
    """Saves a filled-in edit form for a ROM; ValueError if a value is wrong. Returns the changed columns."""
    from workbench_view import parse_form

    directory = Path(directory)
    root = collection_root(directory)
    if root is None:
        from translations import tr

        raise ValueError(tr("game.only_collection"))
    values = parse_form(form)
    with Collection(root) as collection:
        return collection.save_edits(directory.name, rom, values)


def gamelist_path(directory: Path) -> Path:
    """Where the platform's gamelist.xml is read and written: the place recorded, the one found, or
    the platform folder."""
    from workbench_gamelist import GAMELIST_NAME, find_gamelist

    directory = Path(directory)
    root = collection_root(directory)
    if root is not None:
        with Collection(root) as collection:
            record = collection.gamelist_record(directory.name)
        if record and record.get("source"):
            return Path(record["source"])
    return find_gamelist(directory) or directory / GAMELIST_NAME

