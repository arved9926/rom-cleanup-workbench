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

"""Which device a card belongs to (Merkliste 264): the target ID an export leaves on it.

A target is only a folder such as E:\\ROMS, and two handhelds may both have theirs there. So every export writes
<target>/.rcw/target.json: the ID of the device, its name and repository, and the files that export placed. It is
one file, so that a card never carries the ID of one device and the list of another, also after an export cut
short. The systems hide a folder that begins with a dot.
"""
from __future__ import annotations

import json
import os
import uuid
from dataclasses import dataclass, field
from pathlib import Path

CARD_FILE = ".rcw/target.json"
OLD_LIST = ".rcw-export.json"  # up to version 0.51: only the list, without a word whose it is

NEW, OWN, UNKNOWN, OTHER = "new", "own", "unknown", "other"


@dataclass(frozen=True)
class Note:
    """What an export left in a folder; ident None: before the target ID, or not readable."""

    ident: str | None = None
    device: str = ""
    repository: str = ""
    files: tuple = ()


def note_file(folder: Path) -> Path | None:
    """The file of the last export into folder, of this version or an older one."""
    return next((folder / name for name in (CARD_FILE, OLD_LIST) if os.path.isfile(folder / name)), None)


def read_note(folder: Path) -> Note | None:
    path = note_file(Path(folder))
    if path is None:
        return None
    try:
        stored = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return Note()
    if isinstance(stored, dict):
        files, ident = stored.get("files"), stored.get("id")
    else:
        files, stored, ident = stored, {}, None
    files = tuple(name for name in files if isinstance(name, str)) if isinstance(files, list) else ()
    return Note(ident if isinstance(ident, str) and ident else None, str(stored.get("device") or ""),
                str(stored.get("repository") or ""), files)


def note_data(ident: str, device: str, repository: str, files) -> bytes:
    return json.dumps({"id": ident, "device": device, "repository": repository, "files": sorted(files)},
                      indent=1, ensure_ascii=False).encode("utf-8")


@dataclass
class Card:
    """Whose card is in, for one device. state: NEW no export went there; OWN this device's; UNKNOWN an export of
    before the ID, or this device lost its ID (an older database): only the user can tell; OTHER another one's."""

    state: str = NEW
    folders: dict = field(default_factory=dict)  # Path -> its state
    idents: dict = field(default_factory=dict)  # Path -> the ID found there
    note: Note | None = None  # of the folder that decides the state

    @property
    def device(self) -> str:
        return self.note.device if self.note is not None else ""

    def owner(self) -> str:
        """"Handheld B (Repository)" """
        if self.note is None:
            return ""
        return f"{self.note.device} ({self.note.repository})" if self.note.repository else self.note.device


def _state(note: Note | None, ident: str | None, device: str, repository: str) -> str:
    if note is None:
        return NEW
    if note.ident is None:
        return UNKNOWN
    if ident is None:
        return UNKNOWN if (note.device, note.repository) == (device, repository) else OTHER
    return OWN if note.ident == ident else OTHER


def look(folders, ident: str | None, device: str, repository: str, inside: Path | None = None) -> Card:
    """Whose the folders are. inside: the repository's own folder Targets; what lies there is no card, and its
    folder carries the device's name."""
    card = Card()
    order = (NEW, OWN, UNKNOWN, OTHER)
    for folder in map(Path, folders):
        note = read_note(folder)
        state = _state(note, ident, device, repository)
        if note is not None and inside is not None and _below(folder, inside):
            state = OWN
        card.folders[folder] = state
        card.idents[folder] = note.ident if note is not None else None
        if order.index(state) > order.index(card.state):
            card.state, card.note = state, note
    return card


def _below(folder: Path, parent: Path) -> bool:
    try:
        return os.path.commonpath([os.path.normcase(os.path.abspath(folder)),
                                   os.path.normcase(os.path.abspath(parent))]) == os.path.normcase(os.path.abspath(parent))
    except ValueError:  # another drive
        return False


def new_ident() -> str:
    return str(uuid.uuid4())
