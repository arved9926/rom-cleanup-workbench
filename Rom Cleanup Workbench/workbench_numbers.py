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


"""Keeping the list numbers in front of the names (Merkliste 146).

The golden copy drops them ("003.Aero Blasters (U).pce" -> "Aero Blasters (U).pce"). On request they stay, for one
game or for all of a folder of the collection. The number belongs to the game, not to the file: the rules compare
without it and keep one version as ever, and that one gets the number, whichever folder it comes from. So no game
is there twice. Stored in the stamps: "numbers|<folder>" and "number|<folder>|<numbered file>" (keep or drop).

The same key offers a folder of its own for such a list (Merkliste 147): the games of pcengine/Featured Games lie in
"Featured Games" below the golden copy's pcengine then, and only there, in the version the rules keep. Stored as
"subfolder|<folder>"."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

FOLDER_STAMP = "numbers|"
GAME_STAMP = "number|"
OWN_STAMP = "subfolder|"  # + the folder of the collection that is one of its own in the golden copy too (147)
KEEP, DROP = "keep", "drop"


@dataclass
class Numbered:
    """A file of the collection with a list number in front of its name."""

    folder: str  # its folder in the collection
    rom: str
    prefix: str  # the number with what separates it from the name: "003."
    entry: object

    @property
    def number(self) -> int:
        return int(self.prefix.strip(" ._-"))


@dataclass
class NumberChoice:
    """What # on a game of the golden copy offers."""

    numbered: list  # the Numbered files of the game, the one whose number it gets first
    kept: bool  # its number stays
    folder_kept: bool  # the numbers of that file's folder stay
    count: int  # the games of that folder with a number
    lists: list = field(default_factory=list)  # [(subfolder of the collection the game lies in, own folder or not)]

    @property
    def folder(self) -> str:
        return self.numbered[0].folder

    @property
    def prefix(self) -> str:
        return self.numbered[0].prefix


def _decisions(collection) -> tuple[set, dict]:
    """(the folders whose numbers stay, (folder, file) -> keep or drop)."""
    folders, games = set(), {}
    for name, stamp in collection._db.execute("SELECT name, stamp FROM stamps WHERE name LIKE 'number%'"):
        if name.startswith(FOLDER_STAMP):
            folders.add(name[len(FOLDER_STAMP):])
        elif name.startswith(GAME_STAMP):
            folder, rom = name[len(GAME_STAMP):].rsplit("|", 1)  # a folder may hold "|": +Paket2|nes
            games[folder, rom] = stamp
    return folders, games


def key_rows(collection, folder: str) -> list:
    """What the golden copy of a folder depends on here; empty as long as nothing was chosen."""
    prefix = f"{GAME_STAMP}{folder}|"
    return collection._db.execute("SELECT name, stamp FROM stamps WHERE name IN (?, ?) OR substr(name, 1, ?) = ? "
                                  "ORDER BY name", (FOLDER_STAMP + folder, OWN_STAMP + folder, len(prefix),
                                                    prefix)).fetchall()


def own_subfolders(collection) -> list[str]:
    """The folders of the collection that are folders of their own in the golden copy too, the first one first: a
    game in two of them goes into that one. Those of the own collection come before the included ones'."""
    folders = [name[len(OWN_STAMP):] for (name,) in collection._db.execute(
        "SELECT name FROM stamps WHERE name LIKE 'subfolder|%'")]
    return sorted(folders, key=lambda folder: (folder.startswith("+"), folder.casefold()))


def subfolder_name(folder: str) -> str:
    """pcengine/Featured Games -> Featured Games."""
    return folder.rsplit("/", 1)[1]


def _lies_in(place: str, folder: str) -> bool:
    return place == folder or place.startswith(folder + "/")  # in a folder of letters of the list


def kept_subfolders(root: Path, results) -> dict[Path, str]:
    """kept file -> the folder of its own below the platform's it goes to in the golden copy (Merkliste 147): that of
    the first list any file of its game lies in, also one that is marked."""
    from workbench_db import Collection, folder_key

    with Collection(root) as collection:
        own = own_subfolders(collection)
    if not own:
        return {}
    keys: dict[Path, str] = {}

    def place(entry) -> str:
        parent = entry.path.parent
        if parent not in keys:
            keys[parent] = folder_key(root, parent)
        return keys[parent]

    given = {}
    for result in results:
        places = {place(entry) for entry in result.keep + result.marked}
        folder = next((folder for folder in own if any(_lies_in(where, folder) for where in places)), None)
        if folder is not None:
            given.update((entry.path, subfolder_name(folder)) for entry in result.keep)
    return given


def keep_own_subfolder(root: Path, folder: str, keep: bool) -> None:
    """The folder of the collection is one of its own in the golden copy too, or no longer; the next F12 does it."""
    from workbench_db import Collection

    with Collection(root) as collection:
        if keep:
            collection.set_stamp(OWN_STAMP + folder, KEEP)
        else:
            with collection._db:
                collection._db.execute("DELETE FROM stamps WHERE name = ?", (OWN_STAMP + folder,))


def numbered_games(root: Path, results) -> list[tuple[object, list[Numbered]]]:
    """(game, its files with a list number), for the games that have any; never in an arcade folder, where a
    number is a set's name (1942.zip), nor in ports."""
    from rom_cleanup_workbench import _FILE_NUMBER_RE, list_numbered
    from workbench_db import folder_key
    from workbench_enrich import is_arcade_folder
    from workbench_golden import list_number_width, strip_list_number
    from workbench_ports import ports_folder

    names: dict[Path, list] = {}
    for result in results:
        for entry in result.keep + result.marked:
            names.setdefault(entry.path.parent, []).append(entry.path.name)
    folders = {directory: folder_key(root, directory) for directory in names}
    skipped = {directory for directory in names if is_arcade_folder(folders[directory]) or ports_folder(directory)}
    widths = {directory: list_number_width(files) for directory, files in names.items() if directory not in skipped}
    found = []
    for result in results:
        entries = result.keep + result.marked
        single = {id(entry) for entry in list_numbered(entries)}
        numbered = []
        for entry in entries:
            directory, name = entry.path.parent, entry.path.name
            if directory in skipped:
                continue
            bare = strip_list_number(name, widths[directory])
            if bare == name and id(entry) in single and "/" not in folders[directory]:
                bare = _FILE_NUMBER_RE.sub("", name, count=1)
            if bare != name:
                numbered.append(Numbered(folders[directory], name, name[: len(name) - len(bare)], entry))
        if numbered:
            kept = {id(entry) for entry in result.keep}
            # The kept file's own number, else that of the list's file of the same region (012 Cadash (U) for
            # Cadash (USA), not 011 Cadash (J)), else the lowest.
            regions = {tag for entry in result.keep for tag in entry.tags}
            numbered.sort(key=lambda item: (id(item.entry) not in kept, not regions & set(item.entry.tags), item.number))
            found.append((result, numbered))
    return found


def _active(numbered: list[Numbered], folders: set, games: dict) -> list[Numbered]:
    """Those of a game's numbered files whose number stays; one dropped by hand drops it for the game."""
    decisions = [games.get((item.folder, item.rom)) for item in numbered]
    if DROP in decisions:
        return []
    return [item for item, decision in zip(numbered, decisions) if decision == KEEP or item.folder in folders]


def kept_numbers(root: Path, results) -> dict[Path, str]:
    """kept file -> the number its name gets in the golden copy."""
    from rom_cleanup_workbench import _INDEX_SUFFIXES
    from workbench_db import Collection

    with Collection(root) as collection:
        folders, games = _decisions(collection)
    if not folders and not games:
        return {}
    given = {}
    for result, numbered in numbered_games(root, results):
        active = _active(numbered, folders, games)
        if not active:
            continue
        own = {id(item.entry): item.prefix for item in active}
        listing = any(entry.path.suffix.casefold() in _INDEX_SUFFIXES for entry in result.keep)
        for entry in result.keep:
            prefix = own.get(id(entry), None if listing else active[0].prefix)  # a .cue names its files: no new name
            if prefix:
                given[entry.path] = prefix
    return given


def numbered_title(title: str | None, prefix: str) -> str | None:
    """The name in the gamelist.xml for a game whose file keeps its number, so that a device sorts by it."""
    from rom_cleanup_workbench import _GAME_NUMBER_RE

    if not title:
        return title
    match = _GAME_NUMBER_RE.match(title)
    if match and match.group().strip(" ._-") == prefix.strip(" ._-"):
        title = title[match.end():]
    return prefix + title


def number_choice(root: Path, game, config) -> NumberChoice | None:
    """What # can do for a game of the golden copy; None if no file of it has a list number or lies in a subfolder
    of the collection."""
    from workbench_db import Collection, folder_key, folder_path, open_platform, with_own_settings
    from workbench_enrich import is_arcade_folder
    from workbench_ports import ports_folder

    directory = folder_path(root, game.source_folder)
    with Collection(root) as collection:
        folders, games = _decisions(collection)
        members = collection.members(game.source_folder)
        config = with_own_settings(config, collection.own_config(members[0]))
        own = own_subfolders(collection)
    results = open_platform(root, directory, config)
    found = numbered_games(root, results)
    path = directory / game.source_rom
    numbered = next((numbered for result, numbered in found if any(entry.path == path for entry in result.keep)), None)
    lists = []
    if not is_arcade_folder(game.folder) and not ports_folder(directory):  # a clone needs its parent set beside it
        result = next((result for result in results if any(entry.path == path for entry in result.keep)), None)
        places = {folder_key(root, entry.path.parent) for entry in result.keep + result.marked} if result else set()
        lists = [(folder, folder in own) for folder in sorted(members, key=lambda name: (name.startswith("+"),
                                                                                         name.casefold()))
                 if "/" in folder and any(_lies_in(place, folder) for place in places)]
    if numbered is None:
        return NumberChoice([], False, False, 0, lists) if lists else None
    active = _active(numbered, folders, games)
    if active:
        numbered = active + [item for item in numbered if item not in active]
    folder = numbered[0].folder
    count = sum(any(item.folder == folder for item in items) for _result, items in found)
    return NumberChoice(numbered, bool(active), folder in folders, count, lists)


def keep_game_number(root: Path, choice: NumberChoice, keep: bool) -> None:
    """The number of one game stays or goes, whatever holds for its folder; the next F12 does it."""
    from workbench_db import Collection

    with Collection(root) as collection:
        folders, _games = _decisions(collection)
        with collection._db:
            for item in choice.numbered:
                collection._db.execute("DELETE FROM stamps WHERE name = ?", (f"{GAME_STAMP}{item.folder}|{item.rom}",))
        for item in choice.numbered:
            if not keep and item.folder in folders:
                collection.set_stamp(f"{GAME_STAMP}{item.folder}|{item.rom}", DROP)
        first = choice.numbered[0]
        if keep and first.folder not in folders:
            collection.set_stamp(f"{GAME_STAMP}{first.folder}|{first.rom}", KEEP)


def keep_folder_numbers(root: Path, folder: str, keep: bool) -> None:
    """The numbers of all games of a folder of the collection stay or go; choices for single games of it end."""
    from workbench_db import Collection

    with Collection(root) as collection:
        prefix = f"{GAME_STAMP}{folder}|"
        with collection._db:
            collection._db.execute("DELETE FROM stamps WHERE name = ? OR substr(name, 1, ?) = ?",
                                   (FOLDER_STAMP + folder, len(prefix), prefix))
        if keep:
            collection.set_stamp(FOLDER_STAMP + folder, KEEP)


def choice_question(game, choice: NumberChoice) -> tuple[str, list]:
    """(text, buttons) of the question behind #, for the window and the terminal."""
    from translations import tr
    from workbench_db import shown_key

    texts, buttons = [], []
    if choice.numbered:
        texts.append(tr("number.prompt", name=game.file, number=choice.prefix.strip(" ._-"),
                        folder=shown_key(choice.folder), count=choice.count))
        buttons += [("number.drop_game" if choice.kept else "number.keep_game", "game"),
                    ("number.drop_folder" if choice.folder_kept else "number.keep_folder", "folder")]
    if choice.lists:
        texts.append(tr("number.own_prompt", name=game.file,
                        folders=", ".join(shown_key(folder) for folder, _own in choice.lists)))
        buttons += [(tr("number.drop_own" if own else "number.keep_own", folder=subfolder_name(folder)),
                     f"{OWN_STAMP}{folder}") for folder, own in choice.lists]
    return "\n\n".join(texts), [*buttons, ("settings.cancel", None)]


def apply_choice(root: Path, game, choice: NumberChoice, answer: str) -> str:
    """Stores the answer; returns the line for the status."""
    from translations import tr
    from workbench_db import shown_key

    if answer.startswith(OWN_STAMP):
        folder = answer[len(OWN_STAMP):]
        own = dict(choice.lists)[folder]
        keep_own_subfolder(root, folder, not own)
        return tr("number.own_dropped" if own else "number.own_kept", folder=shown_key(folder))
    if answer == "game":
        keep_game_number(root, choice, not choice.kept)
        return tr("number.game_dropped" if choice.kept else "number.game_kept", name=game.file)
    keep_folder_numbers(root, choice.folder, not choice.folder_kept)
    return tr("number.folder_dropped" if choice.folder_kept else "number.folder_kept", folder=shown_key(choice.folder))
