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

"""The first page: which folder holds the collection, where its game repository goes and its name (Merkliste 328).

The window and the terminal version show it; what it says about the two folders is decided here. It only reads.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from translations import tr

EMPTY, GOOD, NOTE, BAD, KNOWN = "empty", "good", "note", "bad", "known"
_NAMED = 6  # so many platform folders are named


@dataclass(frozen=True)
class Checked:
    """What the page says below one of its two folders; only BAD and EMPTY keep the repository from being created."""

    state: str
    text: str = ""
    folder: Path | None = None
    repository: Path | None = None  # KNOWN: the game repository that can be opened instead

    @property
    def possible(self) -> bool:
        return self.state in (GOOD, NOTE, KNOWN)


def _typed(text: str) -> Path | None:
    text = text.strip().strip('"').strip()
    return Path(text) if text else None


def check_roms(text: str, settings_path: Path | None = None) -> Checked:
    """The collection's folder: is it there, does it hold platform folders, does it have a game repository?"""
    folder = _typed(text)
    if folder is None:
        return Checked(EMPTY)
    try:
        return _check_roms(folder, settings_path)
    except OSError as error:
        return Checked(BAD, tr("setup.unreadable", error=error.strerror or error), folder)


def _check_roms(folder: Path, settings_path: Path | None) -> Checked:
    from rom_cleanup_workbench import _is_hidden, rom_files
    from workbench_db import SIDE_FILE_EXTENSIONS, is_collection, other_system_message, read_repository, repository_of
    from workbench_platforms import system_of
    from workbench_state import known_repository_of

    if not folder.is_absolute() or not folder.is_dir():
        return Checked(BAD, tr("setup.not_found"), folder)
    refused = other_system_message(folder)
    if refused is not None:
        return Checked(BAD, refused, folder)
    if read_repository(folder) is not None:
        return Checked(BAD, tr("setup.roms_is_repository"), folder, folder)
    known = repository_of(folder) or (known_repository_of(settings_path, folder) if settings_path else None)
    if known is not None:
        return Checked(KNOWN, tr("setup.roms_known", name=known.name, folder=known.folder), folder, known.folder)
    if any(path.suffix.casefold() not in SIDE_FILE_EXTENSIONS for path in rom_files(folder)):
        return Checked(BAD, tr("setup.roms_platform", folder=folder.parent), folder)
    if not is_collection(folder):
        return Checked(BAD, tr("setup.roms_empty"), folder)
    names = sorted((child.name for child in folder.iterdir() if child.is_dir() and not _is_hidden(child)),
                   key=str.casefold)
    platforms = [name for name in names if system_of(name) is not None]
    if not platforms:
        return Checked(NOTE, tr("setup.roms_unknown", names=_some(names)), folder)
    return Checked(GOOD, tr("setup.roms_good", names=_some(platforms)), folder)


def _some(names: list[str]) -> str:
    return ", ".join(names[:_NAMED]) + (" …" if len(names) > _NAMED else "")


def check_place(text: str, roms: Path | None = None) -> Checked:
    """The folder that becomes the game repository of roms; one that is not there yet is created with it."""
    folder = _typed(text)
    if folder is None:
        return Checked(EMPTY)
    try:
        return _check_place(folder, roms)
    except OSError as error:
        return Checked(BAD, tr("setup.unreadable", error=error.strerror or error), folder)


def _check_place(folder: Path, roms: Path | None) -> Checked:
    from workbench_db import _inside, _same_key, other_system, other_system_message, read_repository
    from workbench_devices import not_mounted

    if not folder.is_absolute() or not Path(folder.anchor).is_dir():
        return Checked(BAD, tr("setup.no_drive"), folder)
    if roms is not None and _inside(folder, roms):
        return Checked(BAD, tr("setup.place_inside"), folder)
    if not_mounted(folder):
        return Checked(BAD, tr("repository.not_mounted", folder=folder), folder)
    if not folder.exists():
        return Checked(GOOD, tr("setup.place_new"), folder)
    if not folder.is_dir():
        return Checked(BAD, tr("setup.not_found"), folder)
    if other_system(folder) is not None:
        return Checked(BAD, other_system_message(folder), folder)
    existing = read_repository(folder)
    if existing is not None:
        same = roms is not None and _same_key(existing.originals) == _same_key(roms)
        return Checked(BAD, tr("setup.place_same" if same else "setup.place_taken", name=existing.name,
                               originals=existing.originals), folder, folder)
    if any(os.scandir(folder)) and not (roms is not None and _inside(roms, folder)):
        return Checked(NOTE, tr("setup.place_full"), folder)
    return Checked(GOOD, tr("setup.place_good"), folder)


def proposal(roms: Path) -> tuple[Path, str]:
    """The place and the name the page fills in for a collection."""
    from workbench_db import proposed_name, proposed_repository

    return proposed_repository(roms), proposed_name(roms)


def is_openable(folder: Path) -> bool:
    """Whether "Open an existing one..." can take this folder: a game repository, or a collection that has one."""
    from workbench_db import originals_of, other_system_message

    return originals_of(folder) is not None or other_system_message(folder) is not None  # its reason is told
