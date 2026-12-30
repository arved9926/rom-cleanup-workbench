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

"""Export: the golden copy, laid out anew for a target system in Targets/<target system> of the game repository.

The golden copy is only read, the collection not at all. Each platform of the golden copy goes into the
folder the target system expects for its system (snes -> SFC on Anbernic's stock Linux); systems the target
does not know, and folders without a known system, are left out. Where the target keeps several systems in
one folder (nes and famicom in FC), a file of the same name and other content gets the source folder's name
added. A file the target holds already, with the same size and time, is not copied again, so a second export
copies only what changed. Files in the target that the export does not name stay. Always real copies (a
change on a copy never reaches the golden copy); the dry run names the space needed and stops without it.

Game information and media go along in the form of the target, read from the golden copy's gamelist.xml:
Knulli and Batocera get the gamelist.xml and the media in the platform folder, as in the golden copy;
Anbernic's stock Linux one picture per game, Imgs/<ROM name>.png, and no gamelist; Android (ES-DE)
ES-DE/gamelists/<system>/gamelist.xml and the media in ES-DE/downloaded_media/<system>/<covers, screenshots
...>, named like the ROM; muOS the games in ROMS/<folder muOS knows> and box art, preview, a manual that is a text and the
description in MUOS/info/catalogue/<system>/<box, preview, manual, text>/<ROM name> (Merkliste 80); Anbernic's
RGLauncher (Android) a gamelist.xml with name, description and one picture per game, images/<ROM name>, both
in the platform folder (Merkliste 311).
"""
from __future__ import annotations

import os
import re
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

import workbench_cards
from workbench_platforms import (
    ANBERNIC_ANDROID, ANBERNIC_LINUX, BACKENDS, BATOCERA, MUOS, ONION, RETROPIE, RGLAUNCHER, base_backend,
    media_root, muos_catalogue, target_name,
)

# The folder below the target that holds the platform folders.
ROOT_FOLDERS = {BATOCERA: "roms", ANBERNIC_LINUX: "Roms", ANBERNIC_ANDROID: "ROMs", MUOS: "ROMS", RETROPIE: "roms",
                ONION: "Roms", RGLAUNCHER: "Roms"}
TARGETS_FOLDER = "Targets"  # in the game repository, beside Golden Copy
# In the folder of a profile's export: whose it is, and the files that export wrote, so that the next one removes
# what the profile no longer takes (and nothing else).
EXPORT_LIST = workbench_cards.CARD_FILE
# So many games of the last export must go, and this share of them, for a question of its own (Merkliste 264).
MANY_GAMES, MANY_SHARE = 10, 0.25
# The folder of each target system in Targets (Knulli takes the one of Batocera).
TARGET_FOLDERS = {BATOCERA: "Batocera", ANBERNIC_LINUX: "Anbernic Linux", ANBERNIC_ANDROID: "Anbernic Android",
                  MUOS: "muOS", RETROPIE: "RetroPie", ONION: "Onion",
                  RGLAUNCHER: "Anbernic RGLauncher"}
# Folders of a platform that hold media, not games: the games' media go along by the database instead.
_MEDIA_FOLDERS = {"media", "downloaded_images", "downloaded_media", "imgs", "art", "artwork"}
# Anbernic's stock Linux shows one picture per game: the first category a game has, in this order.
_PICTURE_ORDER = ("boxart", "box", "cover", "3dbox", "image", "screenshot", "thumbnail", "mix", "miximage",
                  "titlescreen", "titleshot", "marquee", "wheel", "logo")
# ES-DE's media folders by our categories; a game gets the first of its categories for each folder.
_ESDE_FOLDERS = {
    "boxart": "covers", "box": "covers", "cover": "covers", "thumbnail": "covers", "3dbox": "3dboxes",
    "backcover": "backcovers", "boxback": "backcovers", "image": "screenshots", "screenshot": "screenshots",
    "titlescreen": "titlescreens", "titleshot": "titlescreens", "marquee": "marquees", "wheel": "marquees",
    "logo": "marquees", "video": "videos", "manual": "manuals", "fanart": "fanart", "mix": "miximages",
    "miximage": "miximages", "physicalmedia": "physicalmedia", "cartridge": "physicalmedia",
}
# Folders of a platform with DAT files of a ROM manager: no part of an export (Merkliste 48).
_DAT_FOLDERS = {"clrmamepro", "dat", "dats"}
# Folders an emulator keeps among the games (a core's cfg, hi and nvram, PPSSPP's own folder, PSP save data):
# what lies in them is the emulator's, like a save game beside a ROM.
_EMULATOR_PARTS = {"ppsspp", "savedata", "ini"}
# Media tags the golden copy's gamelist.xml may hold that are read as extra tags: exported like the others
# (Merkliste 42: <snap> named a video that never went along).
_EXTRA_MEDIA = {"snap", "title", "thumb"}
# Where a medium from outside the platform folder (ES-DE's downloaded_media) goes for Knulli and Batocera.
_BATOCERA_FOLDERS = {"video": "videos", "manual": "manuals"}


# File types the RGLauncher does not list though its emulators start them: on the card the game gets the other
# ending of its system (Merkliste 312: of 444 SNES games it showed the 362 that were no .sfc).
_LAUNCHER_ENDINGS = {"snes": {".sfc": ".smc"}}


def _shown_as(backend: str, system: str, relative: str, others) -> str:
    """The path a game gets in the target so that its launcher lists it. others: the platform's files, casefolded;
    beside a Game.smc of its own, Game.sfc becomes Game [sfc].smc."""
    path = PurePosixPath(relative)
    ending = _LAUNCHER_ENDINGS.get(system, {}).get(path.suffix.casefold()) if backend == RGLAUNCHER else None
    if ending is None:
        return relative
    shown = path.with_name(path.stem + ending)
    if str(shown).casefold() in others:
        shown = path.with_name(f"{path.stem} [{path.suffix[1:]}]{ending}")
    return str(shown)


def backend_label(backend: str) -> str:
    from translations import tr

    return tr(f"export.backend.{backend}")


@dataclass
class ExportPlatform:
    """One platform of the export: where it goes and what is copied."""

    folder: str
    system: str
    target: str  # the folder name in the target system
    copies: list = field(default_factory=list)  # [(relative source path, relative target path)], with "/"
    current: int = 0  # files the target holds already, unchanged
    renamed: list = field(default_factory=list)  # the copies whose name gets "[folder]": same name, other content
    size: int = 0  # bytes to copy
    names: dict = field(default_factory=dict)  # every game file's relative path -> its path in the target
    # [(source path, target path, convert to PNG: True, or what is drawn of it: workbench_composed.Composed)]
    media: list = field(default_factory=list)
    media_current: int = 0  # media the target holds already
    no_png: int = 0  # pictures for Anbernic Linux that are no PNG and cannot be converted here
    wanted: set = field(default_factory=set)  # every medium this export puts in place
    replaced: set = field(default_factory=set)  # of the copies: those the target has in another state


@dataclass
class ExportPlan:
    root: Path
    backend: str
    target: Path  # the folder the platform folders go into (…/Roms)
    platforms: list
    skipped: list  # [(folder, reason)]
    problem: str | None = None
    gamelists: list = field(default_factory=list)  # [(path, text)]: new or changed gamelist.xml files
    outdated: list = field(default_factory=list)  # platform folders whose golden copy is missing or out of date
    free: int | None = None  # bytes free on the drive of the target
    needed: int | None = None  # bytes that must be free for it: less than size where it replaces or removes files
    clear_only: bool = False  # it fits only after the folders with foreign games were emptied (Merkliste 128)
    cleared_free: int | None = None  # bytes free after that, and the bytes needed then: worked out only if
    cleared_needed: int | None = None  # there is too little room as it is
    missing: int = 0  # bytes still missing after that (or, without foreign games, as it is), Merkliste 129
    others: list = field(default_factory=list)  # [(folder, bytes)]: platform folders of the target this export
    # does not write into, the largest first; they may be emptied to make the room that is missing
    clear_others: bool = False  # it fits only after some of the others were emptied too
    profile: str | None = None  # the profile exported (workbench_profiles); None: the whole golden copy
    wanted: set = field(default_factory=set)  # every file this export puts in place (written or already there)
    deletions: list = field(default_factory=list)  # files an earlier export wrote that are no longer taken (a
    # profile's: all it no longer takes; the whole golden copy's: the games locked since)
    esde: Path | None = None  # Android: ES-DE's folder (gamelists, downloaded_media); muOS: its MUOS folder
    texts: list = field(default_factory=list)  # [(path, text)]: muOS's descriptions, catalogue/<system>/text
    foreign_subfolders: dict = field(default_factory=dict)  # {"nes/HACKS": files}: no entry names them (87)
    own: set = field(default_factory=set)  # the files an earlier export of the profile wrote (EXPORT_LIST)
    foreign: list = field(default_factory=list)  # [(target folder, games)]: games there no export of it wrote
    fresh: bool = False  # the gamelists are written anew, not mixed into what the target has
    parents: int = 0  # arcade parent sets the profile takes only for a clone of theirs (Merkliste 43)
    orphans: list = field(default_factory=list)  # [(folder, clone)]: taken clones whose parent set is missing
    unsupported: list = field(default_factory=list)  # [(folder, game)]: an extension the frontend does not start
    leave_out: list = field(default_factory=list)  # information and media the profile does not transfer (164)
    cluster: int = 1  # bytes the target's drive gives out at a time: a file of 1 byte takes that many (175)
    selection: object = None  # what the profile takes (workbench_profiles.Selection)
    held: int = 0  # bytes the target has of the profile's files: those of earlier exports, and the same ones
    change: int = 0  # bytes the target holds more after the export, less than 0: it makes room (Merkliste 285)
    leftovers: list = field(default_factory=list)  # folders with what a killed export was copying (PART_NAME)
    collection: Path | None = None  # the roms folder it was planned for
    card: object = None  # whose card is in (workbench_cards.Card, Merkliste 264)
    named: set = field(default_factory=set)  # pictures and texts that are taken: _first
    claim: bool | None = None  # the user's word that a card of before the ID is this device's or not
    ident: str | None = None  # the target ID the export leaves there
    repository: str = ""
    composed: bool | None = None  # one picture with stars, players and year (323): asked for; False: cannot be drawn
    going: tuple = (0, 0)  # games of the last export this one removes, of so many
    going_sizes: dict = field(default_factory=dict)  # {path: bytes} of the deletions

    @property
    def files(self) -> int:
        """Everything to write: games, media and gamelists."""
        return (sum(len(platform.copies) + len(platform.media) for platform in self.platforms) + len(self.gamelists)
                + len(self.texts))

    @property
    def nothing(self) -> bool:
        """Nothing to write, to remove or to note: a game that only goes is work too (Merkliste 302)."""
        return not self.files and not self.deletions and not self.settles_card

    @property
    def settles_card(self) -> bool:
        """Whether the export settles whose card it is, also if there is nothing to copy."""
        return self.card is not None and self.card.state == workbench_cards.UNKNOWN

    @property
    def removes_many(self) -> bool:
        gone, held = self.going
        return gone >= MANY_GAMES and gone >= held * MANY_SHARE

    def removal_question(self) -> str:
        from translations import tr
        from workbench_way import count

        return tr("export.many_question", removed=count(self.going[0]), total=count(self.going[1]), profile=self.profile,
                  target=str(self.target))

    @property
    def size(self) -> int:
        return sum(platform.size for platform in self.platforms)

    def message(self) -> str:
        from translations import tr

        lines = [tr("export.profile", profile=self.profile)] if self.profile else []
        lines += [tr("export.question", backend=backend_label(self.backend), target=str(self.target),
                    files=sum(len(platform.copies) for platform in self.platforms), size=_megabytes(self.size),
                    current=sum(platform.current for platform in self.platforms))]
        media = sum(len(platform.media) for platform in self.platforms)
        lines.append(tr("export.media", media=media,
                        current=sum(platform.media_current for platform in self.platforms),
                        gamelists=len(self.gamelists)))
        if self.texts:
            lines.append(tr("export.texts", count=len(self.texts)))
        if self.composed is not None:
            lines.append(tr("export.composed" if self.composed else "export.not_composed"))
        if self.foreign_subfolders:
            lines.append(tr("export.foreign_subfolders", count=sum(self.foreign_subfolders.values()),
                            folders=", ".join(sorted(self.foreign_subfolders, key=str.casefold))))
        no_png = sum(platform.no_png for platform in self.platforms)
        if no_png:
            lines.append(tr("export.no_png", count=no_png))
        shared: dict[str, list[str]] = {}
        for platform in self.platforms:
            shared.setdefault(platform.target, []).append(platform.folder)
        lines.append("\n".join(
            f"{platform.folder} → {platform.target}"
            + (f"  ({tr('export.files', count=len(platform.copies) + len(platform.media))})"
               if platform.copies or platform.media else f"  ({tr('export.unchanged')})")
            for platform in self.platforms))
        together = [f"{target}: {', '.join(folders)}" for target, folders in shared.items() if len(folders) > 1]
        if together:
            lines.append(tr("export.together", folders="\n".join(together)))
        renamed = [(platform.folder, new) for platform in self.platforms for _old, new in platform.renamed]
        if renamed:
            lines.append(tr("export.renamed", count=len(renamed), example=PurePosixPath(renamed[0][1]).name))
        if self.skipped:
            lines.append(tr("export.skipped", folders="\n".join(f"{folder}: {reason}" for folder, reason in self.skipped)))
        if self.parents:
            lines.append(tr("export.parents", count=self.parents))
        if self.orphans:
            shown = [f"{folder}/{clone}" for folder, clone in self.orphans[:10]]
            if len(self.orphans) > 10:
                shown.append("…")
            lines.append(tr("export.orphans", count=len(self.orphans), sets=", ".join(shown)))
        if self.selection is not None and self.selection.no_list:
            folders = self.selection.no_list
            lines.append(tr("export.no_list_one" if len(folders) == 1 else "export.no_list", count=len(folders),
                            folders=", ".join(folders)))
        if self.selection is not None and self.selection.not_checked:
            lines.append(tr("export.not_checked", count=len(self.selection.not_checked)))
        if self.unsupported:
            shown = [f"{folder}/{game}" for folder, game in self.unsupported[:10]]
            if len(self.unsupported) > 10:
                shown.append("…")
            lines.append(tr("export.unsupported", count=len(self.unsupported), backend=backend_label(self.backend),
                            games=", ".join(shown)))
        if self.deletions:
            lines.append(tr("export.no_longer", count=len(self.deletions)))
            if self.going[0]:
                from workbench_way import count

                lines.append(tr("export.games_go", removed=count(self.going[0]), total=count(self.going[1])))
        if self.free is not None:
            lines.append(tr("golden.space", needed=_megabytes(self.size if self.needed is None else self.needed),
                            free=_megabytes(self.free)))
        if self.foreign:
            folders = "\n".join(f"{name}: {count}" for name, count in self.foreign)
            if self.clear_others:
                lines.append(tr("export.foreign_first", folders=folders, target=str(self.target)))
            elif self.clear_only:
                lines.append(tr("export.foreign_full", folders=folders, target=str(self.target),
                                needed=_megabytes(self.cleared_needed), free=_megabytes(self.cleared_free)))
            else:
                lines.append(tr("export.foreign", folders=folders, target=str(self.target)))
        if self.clear_others:
            lines.append(tr("export.others", missing=_megabytes(self.missing)))
        form = {ANBERNIC_LINUX: "picture", ONION: "picture", ANBERNIC_ANDROID: "esde", MUOS: "muos",
                RGLAUNCHER: "launcher"}.get(
            base_backend(self.backend), "gamelist")  # only what this target gets (Merkliste 298)
        lines.append(tr(f"export.rules.{form}", backend=backend_label(self.backend)) + " " + tr("export.rules"))
        return "\n\n".join(lines)


def _megabytes(size: int) -> str:
    from workbench_state import format_mb

    return format_mb(size)


def target_folder(root: Path, backend: str, profile: str | None = None) -> Path | None:
    """The folder that receives the platform folders: Targets/<target system>/<roms, Roms or ROMs> of the
    game repository of the roms folder root, for a profile Targets/<target system>/<profile>/<roms ...>;
    None without one."""
    from workbench_db import repository_of

    repository = repository_of(Path(root))
    if repository is None:
        return None
    device = repository.folder / TARGETS_FOLDER / TARGET_FOLDERS[backend]
    return (device / profile if profile else device) / ROOT_FOLDERS[backend]


def card_of(root: Path, profile) -> "workbench_cards.Card":
    """Whose card is in where the profile exports to (Merkliste 264). Only reads."""
    from workbench_devices import located

    profile = located(Path(root), profile)
    target = Path(profile.games_dir) if profile.games_dir else target_folder(root, profile.backend, profile.name)
    if target is None:
        return workbench_cards.Card()
    esde = Path(profile.esde_dir) if profile.esde_dir else target.parent / media_root(profile.backend)
    return _look(root, profile, target, esde)


def _look(root: Path, profile, target: Path, esde: Path) -> "workbench_cards.Card":
    from workbench_db import repository_of
    from workbench_profiles import target_id

    repository = repository_of(Path(root))
    folders = [target] + ([esde] if profile.backend in (ANBERNIC_ANDROID, MUOS) else [])
    card = workbench_cards.look(folders, target_id(root, profile), profile.name,
                                repository.name if repository is not None else "",
                                repository.folder / TARGETS_FOLDER if repository is not None else None)
    if card.state == workbench_cards.NEW and profile.games_dir:  # empty, but perhaps only another partition of a card
        from workbench_devices import beside

        found = beside(target)
        note = workbench_cards.read_note(found) if found is not None else None
        if note is not None:
            card.state, card.note = workbench_cards.OTHER, note
            card.folders[found], card.idents[found] = workbench_cards.OTHER, note.ident
    return card


def card_refusal(card, profile) -> str:
    """Why nothing is exported to another device's card. There is no button to take it all the same: such a question
    is soon answered with yes. Who means it deletes the folder .rcw or formats the card (Merkliste 299)."""
    from translations import tr

    where = [folder for folder, state in card.folders.items() if state == workbench_cards.OTHER]
    return tr("export.card_other", owner=card.owner(), profile=profile.name, target=str(where[0]),
              folders="\n".join(str(workbench_cards.note_file(folder).parent) for folder in where))


def card_question(card, profile) -> tuple[str, tuple]:
    """(text, buttons) before a card is used whose device is not known; the answer is export_plan's claim, None:
    cancelled."""
    from translations import tr

    where = str(next(folder for folder, state in card.folders.items() if state == card.state))
    return (tr("export.card_unknown", profile=profile.name, target=where),
            (("export.card_yes", True), ("export.card_no", False), ("settings.cancel", None)))


def _inside(path: Path, folder: Path) -> bool:
    try:
        Path(os.path.abspath(path)).relative_to(os.path.abspath(folder))
        return True
    except ValueError:
        return False


def _game_files(directory: Path, skip=()) -> list[str]:
    """What a platform's export copies: its game files and game folders (DOS, ScummVM, multi-disc
    folders), without the gamelist.xml, side files, hidden files, media and emulator folders (hi, nvram,
    saves) and the subfolders in skip (collection subfolders: they go in on their own, if at all)."""
    from workbench_db import EMULATOR_FOLDERS, PLATFORM_SIDE_EXTENSIONS
    from workbench_gamelist import category_of, is_launcher
    from workbench_ports import ports_folder

    ports = ports_folder(directory)  # every folder of it may hold what a start file needs
    found = []
    for current, folders, names in os.walk(directory):
        here = Path(current)
        top = here == directory
        folders[:] = sorted(name for name in folders if not name.startswith(".") and not (
            top and (category_of(name) or name.casefold() in _MEDIA_FOLDERS or name in skip
                     or not ports and (name.casefold() in EMULATOR_FOLDERS or name.casefold().startswith("logs")
                                       or not _holds_games(here / name)))))
        for name in sorted(names):
            if name.startswith(".") or (top and (name.casefold().startswith("gamelist")
                                                 or Path(name).suffix.casefold() in PLATFORM_SIDE_EXTENSIONS)):
                continue
            if is_launcher(name):
                continue  # RetroPie's +Start Amiberry.sh: no game, of no use elsewhere (Merkliste 74)
            found.append((here / name).relative_to(directory).as_posix())
    return found


def _left_out(relative: str) -> bool:
    """What an export never copies: a DAT folder of a ROM manager (mame/clrmamepro) and a gamelist.xml in a
    subfolder (ES-DE reads them only from ES-DE/gamelists and warns at every start, Merkliste 46)."""
    parts = PurePosixPath(relative).parts
    return (len(parts) > 1 and parts[0].casefold() in _DAT_FOLDERS) or parts[-1].casefold().startswith("gamelist")


def emulator_file(relative: str) -> bool:
    """A file of the emulator, not of a game: a save game, save state, setting or arcade board memory beside the
    games (Title.srm, 720.nv) or anything in an emulator's folder (mame2010/cfg, psp/PSP/SAVEDATA). An export
    never copies it (Merkliste 82), and never removes the device's own one (Merkliste 48)."""
    from workbench_db import EMULATOR_FOLDERS
    from workbench_gamelist import is_side_file

    parts = PurePosixPath(relative).parts
    return is_side_file(parts[-1]) or any(part.casefold() in EMULATOR_FOLDERS or part.casefold() in _EMULATOR_PARTS
                                          for part in parts[:-1])


def _holds_games(folder: Path) -> bool:
    """Whether a subfolder of a platform holds anything but side files (backup/gamelist.xml, logs, notes):
    a folder with nothing else is no game folder and stays out."""
    from workbench_db import PLATFORM_SIDE_EXTENSIONS

    for _current, folders, names in os.walk(folder):
        folders[:] = [name for name in folders if not name.startswith(".")]
        if any(not name.startswith(".") and not name.casefold().startswith("gamelist")
               and Path(name).suffix.casefold() not in PLATFORM_SIDE_EXTENSIONS for name in names):
            return True
    return False


class _Listings:
    """The files of the golden copy and of the target, each folder listed once (Merkliste 119): asking the NAS for
    every picture and video on its own, several times, took minutes for 10,000 games. On Windows a listing
    already holds size and time; a folder that is not there costs a single question. For one plan only."""

    def __init__(self):
        self._folders: dict[str, dict] = {}

    def _entry(self, path: Path):
        folder, name = os.path.split(os.path.normpath(path))
        key = os.path.normcase(folder)
        entries = self._folders.get(key)
        if entries is None:
            entries = self._folders[key] = {}
            try:
                with os.scandir(folder) as found:
                    for entry in found:
                        entries[os.path.normcase(entry.name)] = entry
            except OSError:
                pass
        return entries.get(os.path.normcase(name))

    def is_file(self, path: Path) -> bool:
        entry = self._entry(path)
        try:
            return entry is not None and entry.is_file()
        except OSError:
            return False

    def stat(self, path: Path):
        """The file's os.stat_result; None if it is not there."""
        entry = self._entry(path)
        try:
            return entry.stat() if entry is not None else None
        except OSError:
            return None


def _unchanged(source: Path, target: Path, listings: _Listings) -> bool:
    """The target holds the file already: the same size and, to the second, the same time (copy2 and hard
    links keep the time; FAT keeps it to two seconds)."""
    second = listings.stat(target)
    first = listings.stat(source) if second is not None else None
    if first is None:
        return False
    return first.st_size == second.st_size and abs(first.st_mtime - second.st_mtime) <= 2


def golden_platforms(root: Path, config, rows=None) -> tuple[list[tuple[str, str | None]], list[str]]:
    """The platform folders of the golden copy with their systems, and the platform folders of the collection
    whose golden copy is missing or out of date. rows: the overview's, if they are known already."""
    from workbench_db import NO_GAMES_STATES, golden_target, overview, plain_name
    from workbench_golden import GOLDEN_MISSING, GOLDEN_OUTDATED
    from workbench_platforms import system_of

    platforms: dict[str, str | None] = {}
    outdated = []
    for row in overview(root, config) if rows is None else rows:
        if row.merged_into or row.parent or row.state in NO_GAMES_STATES:
            continue
        if row.golden in (GOLDEN_MISSING, GOLDEN_OUTDATED):
            outdated.append(row.folder)
        system = row.system
        if system is None and not row.has_games:
            system = system_of(plain_name(row.folder))  # only game folders (DOS, ScummVM): recognized by the name
        target = golden_target(row)
        if platforms.get(target) is None:  # an empty folder of an included collection must not hide the system
            platforms[target] = system
    return sorted(platforms.items(), key=lambda item: item[0].casefold()), outdated


def export_plan(root: Path, backend: str, config, progress=None, profile=None, fresh: bool = False,
                offer: bool = True, rows=None, count_foreign: bool = True,
                claim: bool | None = None) -> ExportPlan:
    """Plans the export of the golden copy of the roms folder root for backend; reads, changes nothing.
    profile (workbench_profiles.Profile): only what it takes, into its folders (Targets/<its device>/<its name>
    unless it names others, Merkliste 35); the files an earlier export of it wrote and it no longer takes are
    planned for removal, games no export of it wrote are counted as foreign, and the gamelists are mixed into
    those the target has, unless fresh (after its folders were emptied). offer: with too little room, folders
    that could be emptied are offered; not again after that was done. rows: the overview's, if known; without
    count_foreign the target's own games are not counted (the page Devices, which only compares). claim: whether
    a card of before the target ID is this device's (card_question). Of another device's card nothing counts as its
    own: no game there is removed, they are foreign. progress(text, done, total) shows
    one bar over all the passes."""
    from translations import tr
    from workbench_db import _same_content
    from workbench_golden import Stages, _free_space, golden_folder

    # the profile's games, the folders, the media, the target: the shares of the time (Merkliste 191)
    stages = Stages(progress, (45, 7, 40, 8) if profile is not None else (15, 85))
    first = 1 if profile is not None else 0
    checking, media_step, target_step = (stages.step(first + 1), stages.step(first + 2),
                                         stages.step(4) if profile is not None else None)

    root = Path(root)
    if profile is not None:
        from workbench_devices import located

        profile = located(root, profile)
    golden = golden_folder(root)
    chosen = selection = None
    infos: dict[str, list] = {}  # platform folder -> the entries of its gamelist.xml, read once (Merkliste 119)
    listings = _Listings()
    locked: dict[str, set] = {}  # the whole golden copy: the games locked by hand stay out (Merkliste 29)
    if profile is not None:
        from workbench_profiles import select

        backend = profile.backend
        selection = (select(root, profile, only_taken=True, progress=stages.step(1), infos=infos)
                     if golden is not None else None)
        chosen = selection.files() if selection is not None else {}
    elif golden is not None:
        from workbench_profiles import locked_files

        locked = locked_files(root)
    target = target_folder(root, backend, profile.name if profile is not None else None)
    default = target
    if profile is not None and profile.games_dir:
        target = Path(profile.games_dir)
    plan = ExportPlan(golden or root, backend, target or root, [], [])
    plan.profile = profile.name if profile is not None else None
    plan.leave_out = profile.leave_out if profile is not None else []
    if profile is not None and composes(profile):
        from workbench_composed import can_compose

        plan.composed = can_compose()
    plan.fresh = fresh
    if selection is not None:
        plan.selection = selection
        plan.parents = len(selection.parents())
        plan.orphans = selection.orphans
    plan.esde = (Path(profile.esde_dir) if profile is not None and profile.esde_dir
                 else plan.target.parent / media_root(backend))
    if profile is not None:
        from workbench_db import repository_of

        plan.collection, plan.claim = root, claim
        repository = repository_of(root)
        plan.repository = repository.name if repository is not None else ""
        plan.card = _look(root, profile, plan.target, plan.esde)
        plan.ident = profile.target_id
        if plan.card.state == workbench_cards.OTHER:
            plan.problem = card_refusal(plan.card, profile)
            return plan
        for folder, state in plan.card.folders.items():
            if not (state == workbench_cards.UNKNOWN and claim is False):
                plan.own |= set(_exported_before(folder))
                plan.ident = plan.ident or plan.card.idents[folder]  # the device lost it: the card gives it back
        plan.ident = plan.ident or workbench_cards.new_ident()
        if target == default:  # an export before Merkliste 35 kept one list beside ROMs and ES-DE
            plan.own |= set(_exported_before(plan.target.parent))
    if backend not in BACKENDS:
        plan.problem = tr("export.unknown_backend", backend=backend)
        return plan
    if golden is None:
        plan.problem = tr("repository.missing", roms=root)
        return plan
    from workbench_devices import not_mounted

    lost = next((folder for folder in ([plan.target] + ([plan.esde] if backend in (ANBERNIC_ANDROID, MUOS) else []))
                 if not_mounted(folder)), None)
    if lost is not None:
        plan.problem = tr("export.not_mounted", folder=str(lost))
        return plan
    # The folders of their own of lists (Merkliste 147): Anbernic's Linux and Onion show a platform's games in one
    # list, with the pictures beside it; there these games go into the platform folder.
    lists = _list_folders(root)
    platforms, plan.outdated = golden_platforms(root, config, rows)
    platforms = [(name, system) for name, system in platforms if (golden / name).is_dir()]
    if not platforms:
        plan.problem = tr("export.no_golden", golden=str(golden))
        return plan
    planned: dict[str, dict[str, str]] = {}  # target folder -> {relative path casefolded: source folder}
    from workbench_extensions import ES_DE_ANDROID, unsupported
    from workbench_ports import is_start_file, ports_folder

    extensions = ES_DE_ANDROID if backend == ANBERNIC_ANDROID else None  # what the frontend starts per system
    # The folder of the standard name first: its files keep their names where two share a target folder.
    platforms.sort(key=lambda item: (item[0] != item[1], item[0].casefold()))
    if chosen is not None:  # a profile: only the folders it takes from are read and counted (Merkliste 76)
        platforms = [(folder, system) for folder, system in platforms if folder in chosen]
    for number, (folder, system) in enumerate(platforms, 1):
        if checking:
            checking(tr("export.checking", platform=folder), number, len(platforms))
        source_dir = golden / folder
        game_files = _game_files(source_dir)
        if not game_files:
            continue  # nothing but media and the gamelist.xml
        if chosen is not None and folder not in chosen:
            continue  # the profile takes nothing from it
        if system is None:
            plan.skipped.append((folder, tr("export.no_system")))
            continue
        name = target_name(system, backend)
        if name is None:
            plan.skipped.append((folder, tr("export.not_known", system=system, backend=backend_label(backend))))
            continue
        platform = ExportPlatform(folder, system, name)
        taken = planned.setdefault(name.casefold(), {})
        if folder not in infos:
            infos[folder] = _golden_info(source_dir)
        entries = infos[folder]
        games = ({item["rom"].removeprefix("./") for item in entries if item["kind"] == "game"}
                 if extensions and name.casefold() in extensions else set())
        named, foreign = _named_files(source_dir, entries), foreign_subfolders(source_dir)
        flat = lists.get(folder, set()) if base_backend(backend) == ANBERNIC_LINUX else ()
        ports = ports_folder(source_dir)
        starts = ports and any(  # without one of its start files the data of ports are of no use there
            is_start_file(relative) and (chosen is None or relative in chosen[folder])
            and relative not in locked.get(folder, ()) and not unsupported(extensions, name, relative)
            for relative in game_files)
        others = {relative.casefold() for relative in game_files}
        for relative in game_files:
            if _left_out(relative):
                continue
            port_data = ports and not is_start_file(relative)
            if port_data and not starts:
                continue
            if "/" in relative and relative.split("/", 1)[0] in foreign and not named(relative):
                # a collection of games in a subfolder (nes/HACKS) that no entry names: the target has no such
                # folder; a game that is a folder (DOS: Game.pc) goes along (Merkliste 87)
                if emulator_file(relative):
                    continue  # a save game in a list's folder of its own (147): it stays out as everywhere
                key = f"{folder}/{relative.split('/', 1)[0]}"
                plan.foreign_subfolders[key] = plan.foreign_subfolders.get(key, 0) + 1
                continue
            if chosen is not None and relative not in chosen[folder]:
                continue
            if relative in games and unsupported(extensions, name, relative):
                plan.unsupported.append((folder, relative))  # the frontend would skip it (Merkliste 47)
                continue
            if emulator_file(relative) and not (port_data and "/" in relative):
                continue  # save games, save states and settings stay out (Merkliste 82); the device's own stay
            if relative in locked.get(folder, ()):
                for there in {relative, _shown_as(backend, system, relative, others)}:
                    if listings.is_file(target / name / there):
                        plan.deletions.append(target / name / there)  # an earlier export put it there
                continue
            destination = _shown_as(backend, system, relative, others)
            if "/" in relative and relative.split("/", 1)[0] in flat:
                destination = relative.split("/", 1)[1]
            owner = taken.get(destination.casefold())
            if owner is not None and (owner != folder or destination != relative):
                if owner != folder and _same_content(source_dir / relative, golden / owner / relative):
                    continue  # the other platform brings the very same file
                path = PurePosixPath(destination)
                destination = str(path.with_name(f"{path.stem} [{PurePosixPath(folder).name}]{path.suffix}"))
                platform.renamed.append((relative, destination))
            taken[destination.casefold()] = folder
            platform.names[relative] = destination
            plan.wanted.add(target / name / destination)
            if _unchanged(source_dir / relative, target / name / destination, listings):
                platform.current += 1
                continue
            platform.copies.append((relative, destination))
            before = target / name / relative  # the same game under its old ending (Merkliste 312)
            if listings.is_file(target / name / destination) or (
                    PurePosixPath(destination).suffix != PurePosixPath(relative).suffix and before in plan.own
                    and listings.is_file(before)):
                platform.replaced.add(relative)
            stat = listings.stat(source_dir / relative)
            platform.size += stat.st_size if stat is not None else 0
        plan.platforms.append(platform)
    _plan_information(plan, infos, listings, media_step)
    if profile is not None:
        wanted = plan.wanted | {path for platform in plan.platforms for path in platform.wanted}
        plan.deletions = sorted(path for path in plan.own if path not in wanted
                                and not _emulator_path(plan.target, path))
        _plan_old_gamelists(plan)
        # a game that only gets another ending (Merkliste 312) does not go
        plan.going = (len(games_among(plan, plan.deletions) - games_among(plan, wanted)), len(games_among(plan, plan.own)))
        plan.held = sum(stat.st_size for path in plan.own | wanted if (stat := listings.stat(path)) is not None)
        if not fresh and count_foreign:
            plan.foreign = _foreign(plan, target_step)
    plan.free = _free_space(target)
    _check_space(plan, listings, offer and profile is not None, target_step)
    return plan


def _check_space(plan: ExportPlan, listings: _Listings, offer: bool = False, progress=None) -> None:
    """Whether the target has room for the export. What the export itself frees counts: the files it removes
    first and the older copies it replaces, in the order run_export writes. With too little room the export
    stops with a problem, unless emptying the folders with foreign games makes enough (Merkliste 128), or with
    them other platform folders of the target (offer, Merkliste 129)."""
    from translations import tr

    from workbench_golden import PART_NAME

    drive = os.path.splitdrive(plan.target)[0].casefold()
    plan.cluster = cluster = _cluster_size(plan.target)

    def size_of(path: Path) -> int:
        stat = listings.stat(path)
        return on_disk(stat.st_size, cluster) if stat is not None else 0

    def freed(path: Path) -> int:  # a file on another drive (ES-DE's folder) makes no room here
        return size_of(path) if os.path.splitdrive(path)[0].casefold() == drive else 0

    everything = {*plan.wanted, *plan.deletions, *(path for platform in plan.platforms for path in platform.wanted)}
    plan.leftovers = sorted(folder for folder in {path.parent for path in everything}
                            if listings.is_file(folder / PART_NAME))
    used = -sum(freed(path) for path in plan.deletions) - sum(freed(folder / PART_NAME) for folder in plan.leftovers)
    # What is written besides the games and media, at its full size: the texts, the gamelists with the one before
    # kept beside each, the lists of the files, and the room the folders take for the names of new files.
    besides = sum(on_disk(len(text.encode("utf-8")), cluster) - freed(path) for path, text in plan.texts)
    besides += sum(on_disk(len(text.encode("utf-8")), cluster) + freed(path)
                   - freed(path.with_name(path.name + ".bak")) for path, text in plan.gamelists)
    if plan.profile is not None:
        besides += sum(max(0, on_disk(len(data), cluster) - freed(folder / EXPORT_LIST)
                           + (0 if listings.is_file(folder / EXPORT_LIST) else cluster))
                       for folder, data in _export_lists(plan))
    besides += _names_size(everything - set(plan.deletions), listings, cluster)
    used += besides
    plan.needed, written = max(0, used), set()
    copied = 0
    for platform in plan.platforms:
        jobs = [(plan.root / platform.folder / relative, plan.target / platform.target / destination)
                for relative, destination in platform.copies]
        for source, target, convert in [(*job, False) for job in jobs] + platform.media:
            size = on_disk(convert.SIZE, cluster) if _is_composed(convert) else size_of(source)
            used += size - freed(target)
            copied += size
            plan.needed = max(plan.needed, used)
            written.add(os.path.normcase(target))
    plan.change = used
    plan.going_sizes = {path: size_of(path) for path in plan.deletions}
    if plan.free is None or plan.needed <= plan.free:
        return
    needed, free = _megabytes(plan.needed), _megabytes(plan.free)
    if not plan.foreign:
        plan.missing = plan.needed - plan.free
        if not _offer_others(plan, offer, progress):
            plan.problem = tr("export.no_space", needed=needed, free=free) + _space_report(plan)
        return
    wanted = {os.path.normcase(path) for path in plan.wanted}
    wanted.update(os.path.normcase(path) for platform in plan.platforms for path in platform.wanted)
    folders = [plan.target / name for name in sorted({platform.target for platform in plan.platforms})]
    # Emptying takes everything in the folders, also the export's own files there: they are copied again.
    plan.cleared_free, plan.cleared_needed = plan.free, copied + max(0, besides)
    for folder in folders:
        if not _inside(folder, plan.target):
            continue
        for path, size in _sizes(folder, cluster):
            plan.cleared_free += size
            key = os.path.normcase(path)
            if key in wanted and key not in written:
                plan.cleared_needed += size
    plan.cleared_free += sum(freed(path) for path in plan.deletions
                             if not any(_inside(path, folder) for folder in folders))
    if plan.cleared_needed <= plan.cleared_free:
        plan.clear_only = True
        return
    plan.missing = plan.cleared_needed - plan.cleared_free
    if _offer_others(plan, offer, progress):
        return
    plan.problem = tr("export.no_space_cleared", needed=needed, free=free,
                      cleared_needed=_megabytes(plan.cleared_needed), cleared_free=_megabytes(plan.cleared_free)
                      ) + _space_report(plan)


_NEVER_EMPTIED = {"ports"}  # programs of the device beside its games: no platform folder to empty


def _offer_others(plan: ExportPlan, offer: bool, progress=None) -> bool:
    """Looks for platform folders of the target this export does not write into; whether emptying them makes
    the room that is missing. Only folders named like a system, and only those directly in the folder for the
    games: nothing else on the card is ever offered (Merkliste 129)."""
    from translations import tr
    from workbench_platforms import all_systems, system_of, target_name

    if not offer:
        return False
    known = {(target_name(system, plan.backend) or "").casefold() for system in all_systems()} - {""}
    own = {platform.target.casefold() for platform in plan.platforms}
    going = {os.path.normcase(path) for path in plan.deletions}  # they count as free already
    folders = [name for name in _folders_in(plan.target)
               if name.casefold() not in own | _NEVER_EMPTIED and not name.startswith(".")
               and (name.casefold() in known or system_of(name) or system_of(name, "stock"))]
    for number, name in enumerate(folders, 1):
        if progress:
            progress(tr("export.checking_target", platform=name, done=number, total=len(folders)), number, len(folders))
        size = sum(size for path, size in _sizes(plan.target / name, plan.cluster) if os.path.normcase(path) not in going)
        if size:
            plan.others.append((name, size))
    plan.others.sort(key=lambda other: (-other[1], other[0].casefold()))
    plan.clear_others = sum(size for _name, size in plan.others) >= plan.missing
    return plan.clear_others


def _folders_in(folder: Path) -> list[str]:
    try:
        with os.scandir(folder) as entries:
            return sorted((entry.name for entry in entries if entry.is_dir(follow_symlinks=False)), key=str.casefold)
    except OSError:
        return []


_FOLDERS_SHOWN = 10  # folders named in the report on a full target; the rest are summed up


def _space_report(plan: ExportPlan) -> str:
    """What fills the target, below the message that there is too little room (Merkliste 129): how much is
    missing, the folders beside the games by size, and what lies elsewhere on the drive."""
    from translations import tr

    lines = [tr("export.space_missing", missing=_megabytes(plan.missing))]
    sizes = [(name, sum(size for _path, size in _sizes(plan.target / name, plan.cluster))) for name in _folders_in(plan.target)]
    sizes = sorted(((name, size) for name, size in sizes if size), key=lambda entry: (-entry[1], entry[0].casefold()))
    if sizes:
        shown = [f"{name}: {_megabytes(size)}" for name, size in sizes[:_FOLDERS_SHOWN]]
        if len(sizes) > _FOLDERS_SHOWN:
            shown.append(f"…: {_megabytes(sum(size for _name, size in sizes[_FOLDERS_SHOWN:]))}")
        lines.append(tr("export.space_used", target=str(plan.target), folders="\n".join(shown)))
    used = _used_space(plan.target)
    elsewhere = used - sum(size for _name, size in sizes) if used is not None else 0
    if elsewhere >= 1024 * 1024:
        lines.append(tr("export.space_elsewhere", size=_megabytes(elsewhere)))
    if plan.profile is not None:
        lines.append(tr("export.space_profile"))
    return "\n\n" + "\n\n".join(lines)


def _usage(folder: Path):
    """Total, used and free bytes of the folder's drive; None if it does not say."""
    for candidate in (folder, *folder.parents):
        if candidate.exists():
            try:
                return shutil.disk_usage(candidate)
            except OSError:
                return None
    return None


def _used_space(folder: Path) -> int | None:
    usage = _usage(folder)
    return usage.used if usage is not None else None


def on_disk(size: int, cluster: int) -> int:
    """What a file of that size takes on a drive that gives out cluster bytes at a time."""
    return -(-size // cluster) * cluster


def _cluster_size(folder: Path) -> int:
    """The bytes the folder's drive gives out at a time (32 KB on a card of 32 GB, up to 128 KB on larger ones);
    1 if it does not say (Merkliste 175)."""
    for candidate in (folder, *folder.parents):
        if not candidate.exists():
            continue
        try:
            if os.name != "nt":
                status = os.statvfs(candidate)
                return status.f_frsize if 0 < status.f_frsize <= 1024 * 1024 else 1  # NFS may name more
            import ctypes

            drive = os.path.splitdrive(os.path.abspath(candidate))[0] + "\\"
            sectors, size, free, total = (ctypes.c_ulong() for _ in range(4))
            if ctypes.windll.kernel32.GetDiskFreeSpaceW(drive, ctypes.byref(sectors), ctypes.byref(size),
                                                        ctypes.byref(free), ctypes.byref(total)):
                return max(1, sectors.value * size.value)
        except (OSError, AttributeError, ValueError):
            pass
        return 1
    return 1


def _names_size(paths, listings: _Listings, cluster: int) -> int:
    """The room the folders take for the names of the files that are new there: FAT and exFAT keep 13 to 15
    characters of a name in 32 bytes, and a folder grows by whole clusters. Nothing where that is not known."""
    if cluster == 1:
        return 0
    folders: dict[Path, int] = {}
    for path in paths:
        if not listings.is_file(path):
            folders[path.parent] = folders.get(path.parent, 0) + 32 * (3 + len(path.name) // 13)
    for folder in list(folders):  # the new folders above it hold no file, but take room as well
        for above in folder.parents:
            if above in folders or above.is_dir():
                break
            folders[above] = 32
    return sum(on_disk(size, cluster) for size in folders.values())


def _sizes(folder: Path, cluster: int = 1):
    """(path, room it takes) of every file below folder; links are not followed, like when it is emptied."""
    try:
        entries = list(os.scandir(folder))
    except OSError:
        return
    for entry in entries:
        try:
            if entry.is_dir(follow_symlinks=False):
                yield from _sizes(entry.path, cluster)
            else:
                yield entry.path, on_disk(entry.stat(follow_symlinks=False).st_size, cluster)
        except OSError:
            continue


# Fields a frontend writes on the device (how a game was played, what the player set): a gamelist entry of the
# export that replaces one the device has keeps them (Merkliste 35).
DEVICE_TAGS = ("favorite", "hidden", "playcount", "lastplayed", "gametime", "completed", "broken", "nogamecount",
               "nomultiscrape", "hidemetadata", "controller", "altemulator")


def _rom_folder(plan: ExportPlan, gamelist: Path) -> Path:
    """The folder whose games a target gamelist.xml names: its own one, ES-DE's the platform folder in ROMs."""
    if plan.backend == ANBERNIC_ANDROID and _inside(gamelist, plan.esde):
        return plan.target / gamelist.parent.name
    return gamelist.parent


def _key(folder: Path, path: str) -> str | None:
    path = (path or "").strip()
    if not path:
        return None
    full = Path(path) if Path(path).is_absolute() else folder / path.removeprefix("./")
    return os.path.normcase(os.path.normpath(full))


def merge_gamelist(existing: str, new: str | None, folder: Path, own) -> str:
    """The target's gamelist.xml with the export's entries mixed in (Merkliste 35): entries of games no export
    wrote (foreign) stay as they are; the export's own are replaced or added, keeping the fields the device
    set (DEVICE_TAGS); its own entries of games it no longer takes go; of two entries for one file, the
    export's wins. folder: where the entries' paths start; own: the files the export wrote. new None: no
    entries of the export are left."""
    import xml.etree.ElementTree as ET

    try:
        old_root = ET.fromstring(existing)
    except ET.ParseError:
        return new if new is not None else existing
    new_root = ET.fromstring(new) if new is not None else ET.Element("gameList")
    own_keys = {os.path.normcase(os.path.normpath(path)) for path in own}
    fresh = {}
    for element in new_root:
        if element.tag in ("game", "folder"):
            fresh.setdefault(_key(folder, element.findtext("path")), element)
    merged = ET.Element(old_root.tag, old_root.attrib)
    used, foreign, kept = set(), False, False
    for element in old_root:
        key = _key(folder, element.findtext("path")) if element.tag in ("game", "folder") else None
        if key is not None and key in fresh:
            replacement = fresh[key]
            for tag in DEVICE_TAGS:
                value = element.find(tag)
                if value is None:
                    continue
                old = replacement.find(tag)
                if old is None:
                    replacement.append(value)
                    kept = True
                elif (old.text or "").strip() != (value.text or "").strip():
                    replacement[list(replacement).index(old)] = value  # in its place: the order stays (178)
                    kept = True
            merged.append(replacement)
            used.add(key)
        elif key is not None and key in own_keys:
            continue  # the export's own entry of a game it no longer takes
        else:
            merged.append(element)
            foreign = foreign or key is not None
    if new is not None and not foreign and not kept:
        return new  # nothing of the device's: just the export's text
    for element in new_root:
        if element.tag in ("game", "folder") and _key(folder, element.findtext("path")) not in used:
            merged.append(element)
        elif element.tag not in ("game", "folder") and merged.find(element.tag) is None:
            merged.insert(0, element)
    ET.indent(merged, "  ")
    return '<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(merged, encoding="unicode") + "\n"


def _plan_old_gamelists(plan: ExportPlan) -> None:
    """A gamelist.xml an earlier export wrote that this one no longer writes: its own entries go; it is deleted
    only if no entries are left (the device's or foreign ones stay)."""
    import xml.etree.ElementTree as ET

    for path in [path for path in plan.deletions if path.name.casefold() == "gamelist.xml"]:
        try:
            existing = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        text = merge_gamelist(existing, None, _rom_folder(plan, path), plan.own)
        try:
            empty = not any(element.tag in ("game", "folder") for element in ET.fromstring(text))
        except ET.ParseError:
            empty = False
        if not empty:
            plan.deletions.remove(path)
            if text != existing:
                plan.gamelists.append((path, text))


def _foreign(plan: ExportPlan, progress=None) -> list:
    """The platform folders of the target that hold games no export of the profile wrote: (folder, count).
    A file that is just what the export would put there (same size and time) counts as its own."""
    copied = {plan.target / platform.target / destination for platform in plan.platforms
              for _relative, destination in platform.copies}
    from translations import tr
    from workbench_ports import is_start_file, ports_folder

    own = {os.path.normcase(os.path.normpath(path)) for path in plan.own}
    found = []
    folders = sorted({platform.target for platform in plan.platforms}, key=str.casefold)
    for number, name in enumerate(folders, 1):
        if progress:
            progress(tr("export.checking_target", platform=name, done=number, total=len(folders)), number, len(folders))
        folder = plan.target / name
        if not folder.is_dir():
            continue
        count = 0
        ports = ports_folder(folder)
        for relative in _game_files(folder):
            path = folder / relative
            if ports and not is_start_file(relative):
                continue  # the data of a port are no game of their own
            if _left_out(relative) or emulator_file(relative) or relative.casefold().startswith("imgs/"):
                continue
            if os.path.normcase(os.path.normpath(path)) in own:
                continue
            if path in plan.wanted and path not in copied:
                continue  # the export's very file
            count += 1
        if count:
            found.append((name, count))
    return found


def clear_folders(plan: ExportPlan, others=(), progress=None, now: ExportNow | None = None) -> list[str]:
    """Empties the platform folders of the target the export writes into, if they hold foreign games (\"Empty the
    folders\", after two questions), and those of plan.others named in others: everything in them goes, save
    games too. Nothing outside them is touched. The errors. progress(text, done, total) counts what lies directly
    in each folder."""
    from translations import tr

    errors = []
    offered = {name for name, _size in plan.others}
    for name in sorted(({platform.target for platform in plan.platforms} if plan.foreign else set())
                       | (offered & set(others))):
        folder = plan.target / name
        if not folder.is_dir() or not _inside(folder, plan.target):
            continue
        children = list(folder.iterdir())
        for number, child in enumerate(children, 1):
            text = tr("export.emptying", platform=name, done=number, total=len(children))
            if now is not None:
                now.step, now.current = "empty", text
            if progress:
                progress(text, number, len(children))
            try:
                if child.is_dir() and not child.is_symlink():
                    shutil.rmtree(child)
                else:
                    child.unlink()
            except OSError as error:
                errors.append(f"{child}: {error}")
    return errors


def clear_and_export(plan: ExportPlan, root: Path, config, profile, progress=None, others=(),
                     now: ExportNow | None = None):
    """\"Empty the folders\": empties the platform folders plan writes into (if they hold foreign games) and the
    chosen others, plans the export anew and runs it, with fresh gamelists where its own folders were emptied.
    (the new plan, its outcome)."""
    now = now or ExportNow()
    if _card_changed(plan):
        outcome = _other_card(plan, ExportOutcome())
        now.finish(outcome)
        return plan, outcome
    errors = clear_folders(plan, others, progress, now)
    now.step, now.current = "check", ""
    fresh = export_plan(root, plan.backend, config, progress, profile=profile, fresh=bool(plan.foreign), offer=False,
                        claim=plan.claim)
    outcome = run_export(fresh, progress, now)
    if fresh.problem is not None:  # nothing was copied: say so, the folders are empty now (Merkliste 128)
        outcome.errors.append(fresh.problem)
    outcome.errors[:0] = errors
    now.finish(outcome)
    return fresh, outcome


def foreign_choices(plan: ExportPlan) -> tuple:
    """The buttons of the question about games no export of the profile put there: copying beside them is
    offered only if there is room for it (Merkliste 128). With too little room even then, the next question is
    which other folders to empty (Merkliste 129)."""
    if plan.clear_others:
        return (("export.choose_others", "others"), ("settings.cancel", None))
    beside = () if plan.clear_only else (("export.copy_anyway", "go"),)
    return (("export.clear", "clear"), *beside, ("settings.cancel", None))


def foreign_text(plan: ExportPlan, others=()) -> str:
    """Every folder that is emptied, one per line (for the second question): those with foreign games and their
    number, the other ones the export writes into that hold anything, and the chosen others with their size."""
    lines = [f"{plan.target / name}: {count}" for name, count in plan.foreign]
    if plan.foreign:
        named = {name for name, _count in plan.foreign}
        lines += [str(plan.target / name) for name in sorted({platform.target for platform in plan.platforms} - named)
                  if next(_sizes(plan.target / name), None) is not None]
    lines += [f"{plan.target / name}: {_megabytes(size)}" for name, size in plan.others if name in set(others)]
    return "\n".join(lines)


def other_choices(plan: ExportPlan, chosen=()) -> list:
    """The check boxes of the other folders that can be emptied: (text, possible, ticked)."""
    return [(f"{name}: {_megabytes(size)}", True, name in set(chosen)) for name, size in plan.others]


def others_question(plan: ExportPlan, chosen=()) -> str:
    """The question above them; after a choice that is not enough, it begins with how much was chosen."""
    from translations import tr

    size = sum(size for name, size in plan.others if name in set(chosen))
    text = tr("export.others_question", target=str(plan.target), missing=_megabytes(plan.missing))
    return tr("export.others_too_few", chosen=_megabytes(size)) + "\n\n" + text if chosen else text


def others_suffice(plan: ExportPlan, chosen) -> bool:
    return sum(size for name, size in plan.others if name in set(chosen)) >= plan.missing


def _emulator_path(target: Path, path: Path) -> bool:
    """Whether path, in the target's platform folders, is an emulator file (never removed by an export)."""
    try:
        parts = path.relative_to(target).parts
    except ValueError:
        return False
    return len(parts) > 1 and emulator_file(PurePosixPath(*parts[1:]).as_posix())


def _exported_before(folder: Path) -> list[Path]:
    """The files an earlier export of a profile wrote into its folder (EXPORT_LIST)."""
    note = workbench_cards.read_note(folder)
    return [folder / name for name in note.files if ".." not in Path(name).parts] if note is not None else []


def games_among(plan: ExportPlan, paths) -> set:
    """The games of these files of the target: without media and lists, a game of several files once."""
    from workbench_gamelist import category_of

    games = set()
    for path in paths:
        if not _inside(path, plan.target):
            continue
        relative = PurePosixPath(Path(os.path.relpath(path, plan.target)).as_posix())
        inner = relative.parts[1:]
        if not inner or _left_out("/".join(inner)) or len(inner) > 1 and (
                category_of(inner[0]) or inner[0].casefold() in _MEDIA_FOLDERS):
            continue
        games.add((relative.parent, re.sub(r"\s*\((track|disc|disk|cd)\s*\d+[^)]*\)", "", relative.stem,
                                           flags=re.IGNORECASE).casefold()))
    return games


def _list_folders(root: Path) -> dict[str, set]:
    """golden folder -> its subfolders that are lists of the collection (Merkliste 147), as the golden copy was built."""
    from workbench_db import Collection, split_key
    from workbench_numbers import subfolder_name

    found: dict[str, set] = {}
    with Collection(root) as collection:
        lists = {subfolder_name(folder) for folder in (split_key(key)[1] for key in collection.merges()) if "/" in folder}
        for path, (_folder, source, _size, _mtime) in collection.golden_files().items():
            parts = path.split("/")
            if len(parts) > 2 and parts[1] in lists:
                found.setdefault(parts[0], set()).add(parts[1])
    return found


def foreign_subfolders(directory: Path) -> set[str]:
    """The subfolders of a golden platform folder that hold a collection of games (nes/HACKS), not one game
    (DOS: Game.pc): the target has no such folder (Merkliste 86, 87)."""
    from workbench_db import collection_subfolders

    return set(collection_subfolders(directory))


def _named_files(directory: Path, entries: list[dict]):
    """Whether a file of the platform folder belongs to an entry of its gamelist.xml: the game itself, the
    files its .cue, .gdi or .m3u names, or a file inside a game that is a folder."""
    from workbench_profiles import belonging

    files, folders = set(), []
    for item in entries:
        rom = item["rom"].removeprefix("./").rstrip("/")
        if item["kind"] == "folder":
            folders.append(rom.casefold() + "/")
        elif item["kind"] == "game":
            files.add(rom.casefold())
            files.update(relative.casefold() for relative in belonging(directory, rom))
    return lambda relative: (relative.casefold() in files
                             or any(relative.casefold().startswith(prefix) for prefix in folders))


def _golden_info(directory: Path) -> list[dict]:
    """The entries of a platform folder's gamelist.xml in the golden copy, as workbench_db.game_info gives
    them (the golden copy wrote it from the database)."""
    from workbench_gamelist import GAMELIST_NAME, read_gamelist

    gamelist = read_gamelist(directory / GAMELIST_NAME, directory, set(), any_rom=True)
    entries = []
    for entry in gamelist.entries:
        media: dict[str, list] = {}
        for category, path in entry.media:
            media.setdefault(category, []).append(path)
        extra = []
        for tag, text, attributes in entry.extra:
            if tag.casefold() in _EXTRA_MEDIA and text and not text.startswith("<"):
                media.setdefault(tag.casefold(), []).append(text)
            else:
                extra.append([tag, text, attributes])
        entries.append(dict(entry.values, kind=entry.kind, rom=entry.rom, media=media, extra=extra,
                            xml_id=entry.xml_id))
    return entries


def can_convert() -> bool:
    """Whether pictures can be turned into PNG here (Pillow installed)."""
    try:
        import PIL.Image  # noqa: F401
    except ImportError:
        return False
    return True


def composes(profile) -> bool:
    """Whether the profile's device gets one picture with the stars, players and year (Merkliste 323): only where a
    game has a single picture."""
    from workbench_profiles import one_picture

    return profile.composed and one_picture(profile.backend)


def _is_composed(convert) -> bool:
    return convert is not True and bool(convert)


def _source_of(root: Path, folder: str, path: str) -> Path:
    from workbench_db import folder_path

    path = Path(path)
    return path if path.is_absolute() else folder_path(root, folder) / path


def _plan_information(plan: ExportPlan, infos: dict, listings: _Listings, progress=None) -> None:
    """The game information and media of every platform, in the target's form (see the module's text), from
    the golden copy's gamelist.xml files: they hold what the database knew when the golden copy was built.
    infos: their entries per platform folder, as export_plan read them. progress counts the platforms: with
    thousands of media this is the longest part of the planning (Merkliste 119)."""
    from translations import tr
    from workbench_gamelist import build_gamelist
    from workbench_profiles import transferred

    converting = can_convert()
    gamelists: dict[Path, list] = {}  # target gamelist.xml -> entries
    used: dict[Path, Path] = {}  # target medium -> its source: two sources for one name get the folder's name
    for number, platform in enumerate(plan.platforms, 1):
        if progress:
            progress(tr("export.checking_media", platform=platform.folder, done=number, total=len(plan.platforms)),
                     number, len(plan.platforms))
        names = {relative.casefold(): destination for relative, destination in platform.names.items()}
        for relative, destination in platform.names.items():  # a game that is a folder (ace.daphne, 90)
            if "/" in relative and "/" in destination:
                names.setdefault(relative.split("/", 1)[0].casefold(), destination.split("/", 1)[0])
        for item in infos[platform.folder]:
            if item["kind"] not in ("game", "folder"):
                continue
            rom = names.get(item["rom"].removeprefix("./").casefold())
            if rom is None:
                continue  # its file is not exported
            item = transferred(item, plan.leave_out)
            media = {category: [path for path in paths if listings.is_file(_source_of(plan.root, platform.folder, path))]
                     for category, paths in (item.get("media") or {}).items()}
            media = {category: paths for category, paths in media.items() if paths}
            entry = dict(item, rom=rom, media={})
            if base_backend(plan.backend) == BATOCERA:
                for category, paths in media.items():
                    for path in paths:
                        target = _batocera_medium(plan, platform, category, path, used, listings)
                        entry["media"].setdefault(category, []).append(
                            target.relative_to(plan.target / platform.target).as_posix())
                gamelists.setdefault(plan.target / platform.target / "gamelist.xml", []).append(entry)
            elif base_backend(plan.backend) == ANBERNIC_LINUX:
                _anbernic_picture(plan, platform, rom, media, item, converting, listings)
            elif plan.backend == MUOS:
                _muos_media(plan, platform, rom, media, item, converting, listings)
            elif plan.backend == RGLAUNCHER:
                picture = _launcher_picture(plan, platform, rom, media, item, converting, used, listings)
                gamelists.setdefault(plan.target / platform.target / "gamelist.xml", []).append({
                    "kind": item["kind"], "rom": rom, "name": item.get("name"), "description": item.get("description"),
                    "media": {"image": [picture]} if picture else {}})
            else:
                _esde_media(plan, platform, rom, media, used, listings)
                gamelists.setdefault(plan.esde / "gamelists" / platform.target / "gamelist.xml",
                                     []).append(entry)
    for path, entries in sorted(gamelists.items()):
        plan.wanted.add(path)
        text = build_gamelist(entries, None, path.parent.name if plan.backend != RGLAUNCHER else None)
        try:
            existing = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            existing = None
        if existing is not None and not plan.fresh and plan.profile is not None:
            text = merge_gamelist(existing, text, _rom_folder(plan, path), plan.own)
        if existing == text:
            continue
        plan.gamelists.append((path, text))


def _add_medium(platform: ExportPlatform, source: Path, target: Path, used: dict, listings: _Listings,
                convert=False) -> Path:
    """Plans one medium; a target name another source has taken gets the platform folder's name. convert: True for a
    PNG of it, or what is drawn of it (workbench_composed.Composed)."""
    if used.get(target) not in (None, source):
        target = target.with_name(f"{target.stem} [{platform.folder}]{target.suffix}")
    if used.get(target) == source:
        platform.wanted.add(target)
        return target  # named in two categories (image and mix): copied and counted once (Merkliste 187)
    used[target] = source
    platform.wanted.add(target)
    if not convert and _unchanged(source, target, listings):
        platform.media_current += 1
        return target
    if convert:
        from workbench_composed import is_composed

        there = listings.stat(target) if listings.is_file(target) else None
        # a drawn picture: right as long as its time says so; a converted one: kept once written
        if there is not None and (convert.is_at(there) if _is_composed(convert) else not is_composed(there)):
            platform.media_current += 1
            return target
    platform.media.append((source, target, convert))
    stat = listings.stat(source)
    platform.size += convert.SIZE if _is_composed(convert) else stat.st_size if stat is not None else 0
    return target


def _batocera_medium(plan: ExportPlan, platform: ExportPlatform, category: str, path: str, used: dict,
                     listings: _Listings) -> Path:
    """Knulli and Batocera: a medium keeps its place in the platform folder; one from outside it goes to
    images, videos or manuals, under its own name."""
    source = _source_of(plan.root, platform.folder, path)
    relative = PurePosixPath(path)
    if Path(path).is_absolute() or ".." in relative.parts:
        relative = PurePosixPath(_BATOCERA_FOLDERS.get(category, "images"), source.name)
    return _add_medium(platform, source, plan.target / platform.target / relative, used, listings)


_PICTURE_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp")


def anbernic_picture(media: dict) -> str | None:
    """The one picture Anbernic's stock Linux gets of a game's media ({category: [path]}): the first picture
    in _PICTURE_ORDER."""
    for category in _PICTURE_ORDER:
        for path in media.get(category, []):
            if PurePosixPath(path).suffix.casefold() in _PICTURE_SUFFIXES:
                return path
    return None


def esde_media(media: dict) -> list:
    """[(ES-DE's folder, path)]: the first fitting category of a game's media for each of ES-DE's folders."""
    chosen, done = [], set()
    for category in sorted(media, key=lambda name: (_PICTURE_ORDER + (name,)).index(name)):
        folder = _ESDE_FOLDERS.get(category)
        if folder is None or folder in done or not media[category]:
            continue
        done.add(folder)
        chosen.append((folder, media[category][0]))
    return chosen


def exported_media(backend: str, media: dict, composed: bool = False) -> list:
    """The paths of a game's media ({category: [path]}) an export for backend writes: Knulli and Batocera
    all, Anbernic Linux and the RGLauncher one picture, Android (ES-DE) one per ES-DE folder. A profile's size limit counts only
    these (Merkliste 81). composed: the one picture is drawn (323), from this one."""
    if base_backend(backend) in (ANBERNIC_LINUX, RGLAUNCHER):
        picture = _one_picture(media, composed)[0]
        return [picture] if picture is not None else []
    if backend == ANBERNIC_ANDROID:
        return [path for _folder, path in esde_media(media)]
    if backend == MUOS:
        return [path for _kind, path in muos_media(media)]
    return [path for paths in media.values() for path in paths]


_MUOS_PREVIEW = ("image", "screenshot", "titlescreen", "titleshot", "mix", "miximage")
_MUOS_MANUALS = (".txt",)  # muOS shows a manual only as plain text, no PDF (Merkliste 194)


def muos_media(media: dict) -> list:
    """[(muOS's catalogue folder, path)] of a game's media: box (the picture Anbernic Linux gets too), preview
    (a screenshot, another than the box) and manual."""
    chosen = []
    box = anbernic_picture(media)
    if box is not None:
        chosen.append(("box", box))
    for category in _MUOS_PREVIEW:
        found = next((path for path in media.get(category, []) if path != box
                      and PurePosixPath(path).suffix.casefold() in _PICTURE_SUFFIXES), None)
        if found is not None:
            chosen.append(("preview", found))
            break
    manual = next((path for path in media.get("manual", [])
                   if PurePosixPath(path).suffix.casefold() in _MUOS_MANUALS), None)
    if manual is not None:
        chosen.append(("manual", manual))
    return chosen


def _first(plan: ExportPlan, target: Path) -> bool:
    """muOS and Anbernic know a picture or text only by the name of the game without its ending: of Game.sfc and
    Game.smc the first one's is taken. Else each export would replace the one by the other (Merkliste 301)."""
    key = str(target).casefold()
    if key in plan.named:
        return False
    plan.named.add(key)
    return True


def _muos_media(plan: ExportPlan, platform: ExportPlatform, rom: str, media: dict, item: dict,
                converting: bool, listings: _Listings) -> None:
    """muOS: MUOS/info/catalogue/<system's catalogue>/box|preview/<ROM name>.png, manual/<ROM name>.txt (only
    a text, no PDF) and the description as text/<ROM name>.txt (Merkliste 80, 194); a picture in another format is converted if Pillow is
    there, else counted as left out."""
    catalogue = muos_catalogue(platform.system)
    if catalogue is None:
        return
    base = plan.esde / "info" / "catalogue" / catalogue
    stem = PurePosixPath(rom).stem
    for kind, path in muos_media(media):
        source = _source_of(plan.root, platform.folder, path)
        if (kind == "manual" or source.suffix.casefold() == ".png" or converting) and not _first(
                plan, base / kind / stem):
            continue
        if kind == "manual":
            _add_medium(platform, source, base / kind / (stem + source.suffix.casefold()), {}, listings)
        elif source.suffix.casefold() == ".png":
            _add_medium(platform, source, base / kind / (stem + ".png"), {}, listings)
        elif converting:
            _add_medium(platform, source, base / kind / (stem + ".png"), {}, listings, convert=True)
        else:
            platform.no_png += 1
    description = str(item.get("description") or "").strip()
    if description:
        path = base / "text" / (stem + ".txt")
        if not _first(plan, path):
            return
        plan.wanted.add(path)
        try:
            if path.read_bytes() == description.encode("utf-8"):  # with its line ends (Merkliste 177)
                return
        except OSError:
            pass
        plan.texts.append((path, description))


def _one_picture(media: dict, composed: bool | None) -> tuple[str | None, bool | None]:
    """(path, whether it is a clean screenshot) of the one picture a game gets."""
    if not composed:
        return anbernic_picture(media), False
    from workbench_composed import picture

    return picture(media, anbernic_picture)


def _drawn(plan: ExportPlan, item: dict, source: Path, clean: bool | None, listings: _Listings):
    """What is drawn of the source: the picture with stars, players and year, if the device wants it; else False."""
    if not plan.composed:
        return False
    from workbench_composed import composed

    return composed(item, source, listings.stat(source), clean)


def _anbernic_picture(plan: ExportPlan, platform: ExportPlatform, rom: str, media: dict, item: dict, converting: bool,
                      listings: _Listings) -> None:
    """Anbernic's stock Linux: one picture per game, Imgs/<ROM name>.png; a picture in another format is
    converted if Pillow is there, else counted as left out."""
    path, clean = _one_picture(media, plan.composed)
    if path is None:
        return
    source = _source_of(plan.root, platform.folder, path)
    target = plan.target / platform.target / "Imgs" / (PurePosixPath(rom).stem + ".png")
    if (source.suffix.casefold() == ".png" or converting) and not _first(plan, target):
        return
    drawn = _drawn(plan, item, source, clean, listings)
    if drawn:
        _add_medium(platform, source, target, {}, listings, convert=drawn)
    elif source.suffix.casefold() == ".png":
        _add_medium(platform, source, target, {}, listings)
    elif converting:
        _add_medium(platform, source, target, {}, listings, convert=True)
    else:
        platform.no_png += 1


_LAUNCHER_PICTURES = (".png", ".jpg", ".jpeg")


def _launcher_picture(plan: ExportPlan, platform: ExportPlatform, rom: str, media: dict, item: dict, converting: bool,
                      used: dict, listings: _Listings) -> str | None:
    """Anbernic's RGLauncher: one picture per game, images/<ROM name>.<png or jpg>, as its gamelist.xml names it; a
    picture in another format is converted if Pillow is there, else counted as left out (Merkliste 311)."""
    path, clean = _one_picture(media, plan.composed)
    if path is None:
        return None
    source, game = _source_of(plan.root, platform.folder, path), PurePosixPath(rom)
    suffix = source.suffix.casefold()
    convert = _drawn(plan, item, source, clean, listings) or suffix not in _LAUNCHER_PICTURES
    if convert and not converting:
        platform.no_png += 1
        return None
    folder, suffix = plan.target / platform.target, ".png" if convert else suffix
    target = folder / "images" / game.parent / (game.stem + suffix)
    if used.get(target) not in (None, source):  # Game.sfc and Game.smc, each with a picture of its own
        target = target.with_name(game.name + suffix)
    return _add_medium(platform, source, target, used, listings, convert=convert).relative_to(folder).as_posix()


def _esde_media(plan: ExportPlan, platform: ExportPlatform, rom: str, media: dict, used: dict,
                listings: _Listings) -> None:
    """Android with ES-DE: ES-DE/downloaded_media/<system>/<folder>/<ROM name>.<ext>, the first fitting
    category per folder."""
    base = plan.esde / "downloaded_media" / platform.target
    for folder, path in esde_media(media):
        source = _source_of(plan.root, platform.folder, path)
        stem = PurePosixPath(rom).stem
        # a game in a subfolder of the system: ES-DE looks for its media in the same subfolder (Merkliste 147)
        _add_medium(platform, source, base / folder / PurePosixPath(rom).parent / (stem + source.suffix.casefold()), used, listings)


@dataclass
class ExportOutcome:
    copied: int = 0
    converted: int = 0
    gamelists: int = 0
    removed: int = 0  # files of an earlier export of the profile it no longer takes
    errors: list = field(default_factory=list)
    missing: int = 0  # planned files that are not in the target
    missing_gamelists: int = 0
    lost: bool = False  # the target went away: the export stopped (Merkliste 204)

    def message(self, plan: ExportPlan) -> str:
        from translations import tr

        text = tr("export.done", files=self.copied + self.converted, target=str(plan.target))
        if self.missing or self.missing_gamelists:  # first of all: this export is not whole (Merkliste 204)
            text = (tr("export.incomplete", files=self.missing, gamelists=self.missing_gamelists) + "\n"
                    + (tr("export.lost", target=str(plan.target)) + "\n" if self.lost else "")
                    + tr("export.again") + "\n\n" + text)
        if self.gamelists or self.converted:
            text += "\n" + tr("export.done_information", gamelists=self.gamelists, converted=self.converted)
        if self.removed:
            text += "\n" + tr("export.removed", count=self.removed)
        if not self.lost and (self.copied or self.converted or self.gamelists or self.removed):
            text += "\n\n" + tr("export.read_again" if plan.backend != RGLAUNCHER else "export.read_again.launcher")
        if self.errors:
            text += "\n\n" + tr("export.errors", errors="\n".join(self.errors[:20]))
            if len(self.errors) > 20:
                text += "\n" + tr("export.more_errors", count=len(self.errors) - 20)
        return text


@dataclass
class ExportNow:
    """How far an export is (Merkliste 287): the thread that works writes it, the page Devices reads it."""

    name: str = ""  # the device
    step: str = "check"  # check, empty, delete, copy; then done, or part: something is missing
    to_delete: int = 0  # files and bytes an earlier export left and this one takes away
    delete_size: int = 0
    deleted: int = 0
    deleted_size: int = 0
    to_copy: int = 0  # files and bytes to be written
    copy_size: int = 0
    copied: int = 0
    copied_size: int = 0
    held: int | None = None  # bytes of the device's own files before; None: the export did not begin yet
    change: int = 0
    free: int | None = None
    current: str = ""  # the platform at work
    left: str = ""  # the time the step still takes, if that can be told
    errors: int = 0
    finished: float | None = None

    def begin(self, plan: ExportPlan) -> None:
        self.to_delete, self.delete_size = len(plan.deletions), sum(plan.going_sizes.get(path, 0) for path in plan.deletions)
        self.to_copy, self.copy_size = plan.files, plan.size
        self.held, self.change, self.free = plan.held, plan.change, plan.free
        self.step, self.current = "delete" if self.to_delete else "copy", ""

    def finish(self, outcome: ExportOutcome) -> None:
        self.errors, self.left, self.current = len(outcome.errors), "", ""
        self.step = "part" if outcome.errors or outcome.missing or outcome.missing_gamelists else "done"
        self.finished = time.time()


def _export_lists(plan: ExportPlan) -> list:
    """[(folder, content)]: the lists of what an export places, for the next one: one in each of its folders."""
    wanted = plan.wanted | {path for platform in plan.platforms for path in platform.wanted}
    folders = [plan.target] + ([plan.esde] if plan.backend in (ANBERNIC_ANDROID, MUOS) else [])
    return [(folder, workbench_cards.note_data(plan.ident, plan.profile, plan.repository, (
        Path(os.path.relpath(path, folder)).as_posix() for path in wanted if _inside(path, folder))))
        for folder in folders]


def _write_lists(plan: ExportPlan, outcome: ExportOutcome) -> None:
    from workbench_golden import put_in_place
    from workbench_profiles import keep_target_id

    keep_target_id(plan.collection, plan.profile, plan.ident)
    folders = []
    for folder, data in _export_lists(plan):
        folders.append(folder)
        try:
            (folder / EXPORT_LIST).parent.mkdir(parents=True, exist_ok=True)
            put_in_place(folder / EXPORT_LIST, lambda part, data=data: part.write_bytes(data))
            (folder / workbench_cards.OLD_LIST).unlink(missing_ok=True)
        except (OSError, ValueError) as error:
            outcome.errors.append(f"{folder / EXPORT_LIST}: {error}")
    old = plan.target.parent / workbench_cards.OLD_LIST  # the one list of an export before Merkliste 35
    if old.is_file() and plan.target.parent not in folders and plan.esde.parent == plan.target.parent:
        try:
            old.unlink()
        except OSError as error:
            outcome.errors.append(f"{old}: {error}")


_LOST_WAITS = (1, 3)  # seconds: a short gap in the network is no lost target


def _target_lost(target: Path) -> bool:
    """After a failed copy: the target folder is gone (network, card), also after a short wait."""
    import time

    for wait in (*_LOST_WAITS, None):
        if os.path.isdir(target):
            return False
        if wait is not None:
            time.sleep(wait)
    return True


def run_export(plan: ExportPlan, progress=None, now: ExportNow | None = None) -> ExportOutcome:
    """Copies the planned files, always as real copies. The golden copy is only read. A file that cannot be
    copied is named and the others go on; if the target itself is gone, the export stops (Merkliste 204).
    progress(text, done, total) counts the files; now is kept up to date for the page Devices."""
    outcome, now = ExportOutcome(), now or ExportNow()
    if plan.problem is not None:
        return outcome
    if _card_changed(plan):
        _other_card(plan, outcome)
        now.finish(outcome)
        return outcome
    now.begin(plan)
    _copy_export(plan, outcome, progress, now)
    files = sum(len(platform.copies) + len(platform.media) for platform in plan.platforms) + len(plan.texts)
    outcome.missing = max(files - outcome.copied - outcome.converted, 0)
    outcome.missing_gamelists = len(plan.gamelists) - outcome.gamelists
    now.finish(outcome)
    return outcome


def _card_changed(plan: ExportPlan) -> bool:
    """Whether another card is in than at the dry run, which can be minutes ago (Merkliste 264)."""
    if plan.card is None:
        return False
    return any((note.ident if (note := workbench_cards.read_note(folder)) is not None else None) != ident
               for folder, ident in plan.card.idents.items())


def _other_card(plan: ExportPlan, outcome: ExportOutcome) -> ExportOutcome:
    from translations import tr

    outcome.errors.append(tr("export.card_changed", target=str(plan.target)))
    outcome.missing = sum(len(platform.copies) + len(platform.media) for platform in plan.platforms) + len(plan.texts)
    outcome.missing_gamelists = len(plan.gamelists)
    return outcome


def _folder_below(target: Path, path: Path) -> str:
    """The platform folder a file of the target lies in, or nothing."""
    try:
        parts = path.relative_to(target).parts
    except ValueError:  # ES-DE's folder, muOS's catalogue
        return path.parent.name
    return parts[0] if len(parts) > 1 else ""


def _copy_export(plan: ExportPlan, outcome: ExportOutcome, progress, now: ExportNow) -> None:
    """The work of run_export; ends early, with outcome.lost, when the target is gone."""
    from translations import tr
    from workbench_golden import TimeLeft, copy_whole, drop_part, put_in_place

    total, gone = plan.files, len(plan.deletions)

    def state(removed: int, copied: int, platform: str = "") -> str:
        """"150 of 300 files deleted · gba: 3 of 500 transferred" (Merkliste 286)"""
        parts = [tr("export.deleted", done=removed, total=gone)] if gone else []
        if total:
            parts.append((f"{platform}: " if platform else "") + tr("export.transferred", done=copied, total=total))
        return " · ".join(parts)

    def written(size: int) -> None:
        now.copied, now.copied_size = now.copied + 1, now.copied_size + size

    left = TimeLeft(0, files=gone)
    for number, path in enumerate(plan.deletions, 1):  # what an earlier export of it wrote and it no longer takes
        now.current = _folder_below(plan.target, path)
        if progress:
            progress(state(number, 0), number, gone)
        try:
            if path.is_file():
                if path.name.casefold() == "gamelist.xml":
                    shutil.copy2(path, path.with_name(path.name + ".bak"))
                path.unlink()
            outcome.removed += 1
            now.deleted, now.deleted_size = now.deleted + 1, now.deleted_size + plan.going_sizes.get(path, 0)
        except OSError as error:
            outcome.errors.append(f"{path}: {error}")
        left.add(0, files=1)
        now.left, now.errors = left.span(), len(outcome.errors)
    for folder in plan.leftovers:
        drop_part(folder)
    if plan.profile is not None:
        _write_lists(plan, outcome)  # before the files: an export cut short still knows its own (Merkliste 175)
    done = 0
    left = TimeLeft(plan.size, files=sum(len(platform.copies) + len(platform.media) for platform in plan.platforms))
    now.step, now.current, now.left = "copy", "", ""
    made: set[Path] = set()  # folders that are there: asked once, not per file (an SD card answers slowly)
    for platform in plan.platforms:
        source_dir, target_dir = plan.root / platform.folder, plan.target / platform.target
        jobs = [(source_dir / relative, target_dir / destination, False) for relative, destination in platform.copies]
        for source, target, convert in jobs + platform.media:
            done += 1
            now.current, now.left, now.errors = platform.folder, left.span(), len(outcome.errors)
            if progress:
                progress(state(gone, done, platform.folder) + left.text(), done, total)
            try:
                if target.parent not in made:
                    if made and not os.path.isdir(plan.target):  # an unmounted share: never made anew on this disk
                        raise FileNotFoundError(str(plan.target))
                    target.parent.mkdir(parents=True, exist_ok=True)
                    made.add(target.parent)
                if target.exists():
                    target.unlink()  # an older copy: replaced, never written into
                if convert:
                    if _is_composed(convert):
                        from workbench_composed import write

                        put_in_place(target, lambda part, source=source, convert=convert: write(source, part, convert))
                        size = convert.SIZE  # as planned
                    else:
                        from PIL import Image

                        with Image.open(source) as picture:
                            put_in_place(target, lambda part, picture=picture: picture.save(part, "PNG"))
                        size = source.stat().st_size  # as planned: the size of the source
                    outcome.converted += 1
                    left.add(size, files=1)
                    written(size)
                    continue
                copy_whole(source, target)
                outcome.copied += 1
                size = target.stat().st_size
                left.add(size, files=1)
                written(size)
            except Exception as error:  # OSError, or a picture Pillow cannot read
                outcome.errors.append(f"{platform.folder}: {source.name}: {error}")
                if isinstance(error, OSError) and _target_lost(plan.target):
                    outcome.lost = True
                    return
    for path, text in plan.texts:  # muOS's descriptions
        done += 1
        if progress:
            progress(state(gone, done, path.parent.parent.name), done, total)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            put_in_place(path, lambda part, text=text: part.write_bytes(text.encode("utf-8")))  # LF everywhere (177)
            outcome.copied += 1
            written(0)
        except OSError as error:
            outcome.errors.append(f"{path}: {error}")
            if _target_lost(plan.target):
                outcome.lost = True
                return
    for path, text in plan.gamelists:
        done += 1
        if progress:
            progress(state(gone, done, path.parent.name), done, total)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            if path.is_file():  # the one before: kept beside it, only the last (Merkliste 35)
                shutil.copy2(path, path.with_name(path.name + ".bak"))
            temporary = path.with_name(path.name + ".tmp")
            temporary.write_bytes(text.encode("utf-8"))
            os.replace(temporary, path)
            outcome.gamelists += 1
            written(0)
        except OSError as error:
            outcome.errors.append(f"{path}: {error}")
            if _target_lost(plan.target):
                outcome.lost = True
                return
