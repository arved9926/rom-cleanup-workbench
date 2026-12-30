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

"""The golden copy: everything the cleanup keeps, copied into the folder "Golden Copy" of the game repository.

The collection is only read. Cleaning up no longer deletes there: what the rules mark is simply not
copied, and a kept "057 Robocop (USA).nes" arrives as "Robocop (USA).nes". The golden copy has the
form of Knulli and Batocera: the platform folders under their standard names (genesis -> megadrive;
folders of one system go into one, a file of the same name and other content gets "[folder]"), a
fresh gamelist.xml from the database with one medium per game and category, and all media of a
platform in its one folder Media (wherever they lay: images, downloaded_images, ES-DE). Folders without a
known system keep their name; folders marked "no games" (bios) are copied whole.

Every file the program writes there is listed in the database (golden_files). Updating copies what is
new or changed, leaves what is current, and deletes in the golden copy only what it listed itself and
no longer wants; files it did not write are never touched. Platforms that changed since their last
scan, or were never scanned, are left as their golden copy is. A dry run names the numbers and the
space needed; there must be room for them.
"""
from __future__ import annotations

import json
import os
import re
import shutil
from collections import Counter
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path, PurePosixPath

GOLDEN_FOLDER = "Golden Copy"
_THREADS = 16  # folders listed side by side on a network drive (Merkliste 52)
MEDIA_FOLDER = "Media"  # the one folder of a platform in the golden copy that holds its media
GAMELIST = "gamelist"  # the source of a gamelist.xml the golden copy writes itself

# The state of a platform's golden copy in the overview.
GOLDEN_MISSING = "missing"
GOLDEN_CURRENT = "current"
GOLDEN_OUTDATED = "outdated"


def _shown_key(key: str) -> str:
    """A folder key as the overview shows it: "+Backup|A2600" as "Backup: A2600" (Merkliste 77)."""
    from workbench_db import shown_key

    return shown_key(key)


@dataclass
class Job:
    """One file of the golden copy: copied from source, or written from text (a gamelist.xml)."""

    path: str  # relative to the golden copy, with "/"
    folder: str  # the platform folder of the collection it belongs to
    source: Path | None = None
    text: str | None = None

    def size(self) -> int:
        if self.text is not None:
            return len(self.text.encode("utf-8"))
        try:
            return self.source.stat().st_size
        except OSError:
            return 0


@dataclass
class GoldenPlan:
    root: Path  # the roms folder (the collection)
    golden: Path  # the Golden Copy folder
    jobs: list = field(default_factory=list)  # [Job]: new or changed, to write
    deletions: list = field(default_factory=list)  # [relative path]: listed by us, no longer wanted
    current: int = 0  # files that are up to date
    platforms: list = field(default_factory=list)  # [(platform folder, golden folder)] built now
    changed: list = field(default_factory=list)  # platform folders changed since their scan: left alone
    not_scanned: list = field(default_factory=list)  # never scanned: left alone
    skipped: list = field(default_factory=list)  # [(path, reason)] files that cannot be written
    missing: list = field(default_factory=list)  # [(platform folder, rom, category, path)] media whose file is gone
    keys: dict = field(default_factory=dict)  # platform folder -> golden_key, saved when done
    needed: int = 0  # bytes to write
    free: int | None = None  # bytes free on the drive of the golden copy
    problem: str | None = None
    adopted: list = field(default_factory=list)  # [Job]: a scraper's file there already, recorded as ours
    taken_back: "TakeBack | None" = None  # what a scraper added to the golden copy, now in the database
    away: list = field(default_factory=list)  # [(name, folder)] included collections that cannot be reached now
    enriched: list = field(default_factory=list)  # [(name, games)] filled from a collection only for its information
    to_keep: list = field(default_factory=list)  # [path] media taken from another collection, copied into the repository
    whole: bool = True  # every platform was looked at, not only those out of date
    parts: dict = field(default_factory=dict)  # golden file -> the golden file of its game (a disc -> its .m3u, 179)

    @property
    def files(self) -> int:
        return len(self.jobs)

    def has_work(self) -> bool:
        return bool(self.jobs or self.deletions or self.to_keep)

    def left_alone(self) -> list[str]:
        from translations import tr

        lines = []
        if self.changed:
            lines.append(tr("golden.left_changed", folders=", ".join(_shown_key(key) for key in self.changed)))
        if self.not_scanned:
            lines.append(tr("golden.left_not_scanned",
                            folders=", ".join(_shown_key(key) for key in self.not_scanned)))
        return lines

    def message(self) -> str:
        from translations import tr

        lines = [tr("golden.question", golden=str(self.golden), files=len(self.jobs), size=megabytes(self.needed),
                    current=self.current, deleted=len(self.deletions))]
        if self.taken_back is not None and self.taken_back.folders:
            back = self.taken_back
            lines.append(tr("golden.taken_back", folders=", ".join(_shown_key(key) for key in back.folders), games=back.games,
                            fields=back.fields, media=back.media))
        for name, games in self.enriched:
            if games:
                lines.append(tr("golden.enriched", name=name, games=games))
        if self.to_keep:
            lines.append(tr("golden.keep_media", count=len(self.to_keep), folder=DONOR_MEDIA_FOLDER))
        if self.free is not None:
            lines.append(tr("golden.space", needed=megabytes(self.needed), free=megabytes(self.free)))
        changes = Counter(path.split("/", 1)[0] for path in [*(job.path for job in self.jobs), *self.deletions])
        if changes:  # only where something changes, with how many files (Merkliste 140)
            lines.append(tr("golden.platforms", platforms=", ".join(
                f"{_shown_key(name)} ({count})" for name, count in sorted(changes.items(), key=lambda item: item[0].casefold()))))
        current = {target.split("/", 1)[0] for _folder, target in self.platforms} - changes.keys()
        if current:
            lines.append(tr("golden.platforms_current", count=len(current)))
        if self.skipped:
            lines.append(tr("golden.foreign", count=len(self.skipped), example=self.skipped[0][0]))
        if self.missing:
            folder, rom, category, path = self.missing[0]
            lines.append(tr("golden.missing_media", count=len(self.missing), example=f"{_shown_key(folder)}/{rom} ({category}): {path}"))
        if self.away:
            lines.append(tr("golden.sources_away", sources=", ".join(f"{name} ({folder})" for name, folder in self.away)))
        lines += self.left_alone()
        lines.append(tr("golden.rules"))
        return "\n\n".join(lines)


def megabytes(size: int) -> str:
    from workbench_state import format_mb

    return format_mb(size)


def golden_folder(root: Path) -> Path | None:
    """The Golden Copy folder of a roms folder's game repository; None without one."""
    from workbench_db import repository_of

    repository = repository_of(root)
    return None if repository is None else repository.folder / GOLDEN_FOLDER


def golden_built(root: Path | None) -> bool:
    """Whether the game repository of root has a golden copy with anything in it: Export needs one."""
    folder = golden_folder(root) if root is not None else None
    try:
        return folder is not None and any(folder.iterdir())
    except OSError:
        return False


def _stamp(path: Path) -> tuple[int, int] | None:
    try:
        status = path.stat()
    except OSError:
        return None
    return status.st_size, status.st_mtime_ns


def _free_space(folder: Path) -> int | None:
    for candidate in (folder, *folder.parents):
        if candidate.exists():
            try:
                return shutil.disk_usage(candidate).free
            except OSError:
                return None
    return None


PART_NAME = ".rcw-part"  # a file being copied, in the folder it goes to; hidden, so that nothing takes it for a game


def put_in_place(target: Path, write) -> None:
    """write(path) makes a file beside target, which gets target's name only once it is whole: a program killed
    or a card pulled out never leaves a cut file under a game's name (Merkliste 173, 175). What a kill leaves is
    written over by the next file of that folder."""
    import time

    part = target.with_name(PART_NAME)
    try:
        write(part)
        for wait in (0.1, 0.5, 2, None):
            try:
                os.replace(part, target)
                return
            except PermissionError:  # a virus scanner still reads the new file
                if wait is None:
                    raise
                time.sleep(wait)
    except BaseException:
        drop_part(part.parent)
        raise


def copy_whole(source: Path, target: Path) -> None:
    put_in_place(target, lambda part: shutil.copy2(source, part))


def drop_part(folder: Path) -> None:
    """Removes what a killed copy left in a folder."""
    try:
        (folder / PART_NAME).unlink(missing_ok=True)
    except OSError:
        pass


def _cut_copy(source: Path, target: Path) -> bool:
    """target is the beginning of source, then at most zeros: a copy that was cut off under its final name, as
    versions before 0.50.1 left it when they were killed (Merkliste 173). Reads only up to the first difference."""
    try:
        if target.stat().st_size > source.stat().st_size:
            return False
        with open(source, "rb") as first, open(target, "rb") as second:
            while block := second.read(1024 * 1024):
                wanted = first.read(len(block))
                if block != wanted:
                    same = next(place for place, (mine, theirs) in enumerate(zip(block, wanted)) if mine != theirs)
                    if any(block[same:]):
                        return False
                    while block := second.read(1024 * 1024):
                        if any(block):
                            return False
                    return True
        return True
    except OSError:
        return False


def _key(path: Path) -> str:
    return os.path.normcase(os.path.abspath(path))


_walks: dict[str, list[str]] | None = None  # while a plan is made: folder -> its game files, read beforehand


def _game_files(directory: Path) -> list[str]:
    """A folder's game files; the collection subfolders of a platform folder are no part of it (they go in on
    their own when integrated, else not at all)."""
    from workbench_db import collection_subfolders
    from workbench_export import _game_files as game_files

    from workbench_distribute import files_of, walk_key

    if _walks is not None and walk_key(directory) in _walks:
        return list(_walks[walk_key(directory)])
    if getattr(directory, "platform", None):
        return files_of(directory)  # a mixed folder's files of one platform (Merkliste 68)
    return game_files(directory, skip=set(collection_subfolders(directory)))


def _read_walks(directories) -> dict[str, list[str]]:
    """The game files of many folders, read side by side (Merkliste 52): each walk waits on the network drive,
    not on Python, and one after the other they took some 25 s of an F12 on the NAS."""
    from concurrent.futures import ThreadPoolExecutor

    from workbench_distribute import walk_key

    directories = sorted({walk_key(directory): directory for directory in directories}.items())

    def walk(pair):
        key, directory = pair
        try:
            return key, _game_files(directory)
        except OSError:
            return key, None

    with ThreadPoolExecutor(max_workers=_THREADS) as pool:
        return {directory: files for directory, files in pool.map(walk, directories) if files is not None}


def _real_game_files(directory: Path) -> list[str]:
    """_game_files without helper files of a frontend, empty files (Merkliste 45) and files of an emulator
    (Merkliste 89): a folder with only these (easyrpg: Scan_for_new_games.easyrpg, an empty menu.ldb;
    astrocde: mame/cfg/astrocde.cfg) holds no game."""
    from workbench_export import emulator_file
    from workbench_gamelist import is_no_game_file

    found = []
    for relative in _game_files(directory):
        if emulator_file(relative):
            continue
        try:
            size = (directory / relative).stat().st_size if "/" not in relative else None
        except OSError:
            size = None
        if not is_no_game_file(relative, size):
            found.append(relative)
    return found


def _without_initial(relative: str) -> str:
    """A file of a collection subfolder sorted by initial ("A/Alleyway (World).zip") arrives in the platform
    folder without the letter: the golden copy holds the games flat."""
    from rom_cleanup_workbench import _INDEX_FOLDER_RE

    parts = PurePosixPath(relative).parts
    return "/".join(parts[1:]) if len(parts) > 1 and _INDEX_FOLDER_RE.match(parts[0]) else relative


LIST_MINIMUM = 15  # Merkliste 92: so many numbered files at least, else the numbers may be titles (1942, 1943)
LIST_COVERAGE = 0.9  # the numbers fill at least this share of their range; now and then one may be missing


def list_number_width(names) -> int | None:
    """The width of the list numbers of a folder (3 for 001 ... 500), None if its numbers are no list
    (Merkliste 92): at least LIST_MINIMUM games with a number of that width in front, no number twice, the
    numbers filling at least LIST_COVERAGE of their range (Handheld nes: 497 of 1 to 500). Numbers of another
    width stay: "3-D WorldRunner", "1942". Files of one game (Title.cue, Title.bin) count once."""
    from rom_cleanup_workbench import _FILE_NUMBER_RE

    by_width: dict[int, dict[int, set]] = {}
    for name in names:
        match = _FILE_NUMBER_RE.match(PurePosixPath(name).name)
        digits = match.group().strip(" ._-") if match else ""
        if digits.isdigit():
            stem = PurePosixPath(name).name[match.end():].split(".")[0].casefold()
            by_width.setdefault(len(digits), {}).setdefault(int(digits), set()).add(stem)
    for width, numbers in sorted(by_width.items(), key=lambda item: -len(item[1])):
        if len(numbers) < LIST_MINIMUM or any(len(stems) > 1 for stems in numbers.values()):
            continue
        if len(numbers) >= LIST_COVERAGE * (max(numbers) - min(numbers) + 1):
            return width
    return None


def consecutive_numbers(names) -> bool:
    """Whether the folder's files carry list numbers (see list_number_width)."""
    return list_number_width(names) is not None


def strip_list_number(name: str, width: int | None) -> str:
    """name without its list number of that width in front ("116 Battletoads.nes" -> "Battletoads.nes")."""
    from rom_cleanup_workbench import _FILE_NUMBER_RE

    match = _FILE_NUMBER_RE.match(name) if width else None
    if match is None or len(match.group().strip(" ._-")) != width or not match.group().strip(" ._-").isdigit():
        return name
    return name[match.end():] or name


def name_without_number(title: str | None, rom: str) -> str | None:
    """A game's name without the number in front that its file in the golden copy does not have (Merkliste 93):
    "001 Super Mario Bros" for Super Mario Bros.nes -> "Super Mario Bros". A number the file has too stays
    ("1943 - The Battle of Midway" for 1943 - The Battle of Midway.zip), and so does one that belongs to the
    title ("1943: The Battle of Midway")."""
    from rom_cleanup_workbench import _GAME_NUMBER_RE

    match = _GAME_NUMBER_RE.match(title or "")
    if match is None:
        return title
    digits = match.group().strip(" ._-")
    rest = title[match.end():]
    file_number = re.match(r"\d+", PurePosixPath(rom).name)
    if not digits.isdigit() or not rest or rest[0] in ":-" or (file_number and file_number.group() == digits):
        return title
    return rest


def _folder_setting(relative: str, stems) -> bool:
    """An emulator setting of a whole folder (sfc.cfg, smc.cfg in sfc/Featured Games), not of one game (Title
    (USA).cfg beside Title (USA).sfc): no game's file has its name. Merkliste 41."""
    path = PurePosixPath(relative)
    return path.suffix.casefold() == ".cfg" and path.stem.casefold() not in stems


def _mtime(path: Path) -> int:
    """When a file was last changed (0 if it cannot be read)."""
    try:
        return path.stat().st_mtime_ns
    except OSError:
        return 0


_NUMBER_ONLY = re.compile(r"^\d+$")
_REFERENCING = {".cue", ".m3u", ".gdi", ".ccd"}  # files that name other files of the game


def safe_file_name(title: str) -> str:
    """A game's name as a file name on Windows and SD cards: ":" becomes " -", the other signs Windows does
    not allow go, no dot or space at the end (Merkliste 60: "Spider-Man: The Movie" -> "Spider-Man - The Movie")."""
    name = title.replace(":", " -")
    name = re.sub(r'[<>"/\\|?*\x00-\x1f]', "", name)
    name = re.sub(r"\s+", " ", name).strip().rstrip(". ")
    return name


def numbered_renames(files, titles: dict) -> dict[str, str]:
    """Files named only with a number (Handheld psx: 000501.chd, its name only in the gamelist.xml) -> the
    game's name: "Speed Racer.chd". Files of the same number (000501.cue, 000501.bin, 000501.srm) get the same
    name. Only files directly in the folder; a number without a name in the gamelist.xml stays (Merkliste 60)."""
    from rom_cleanup_workbench import _FILE_NUMBER_RE

    groups: dict[str, list[str]] = {}
    for relative in files:
        path = PurePosixPath(relative)
        if _FILE_NUMBER_RE.match(relative):  # 003.Aero Blasters (U).pce has a name
            continue
        if "/" not in relative and _NUMBER_ONLY.match(path.stem.split(".")[0]):
            groups.setdefault(path.stem.split(".")[0], []).append(relative)
    renames = {}
    for number, members in groups.items():
        title = next((titles[member] for member in sorted(members, key=lambda item: PurePosixPath(item).suffix
                                                          not in _REFERENCING) if titles.get(member)), None)
        stem = safe_file_name(title) if title else ""
        if not stem or stem == number:
            continue
        for member in members:
            renames[member] = stem + member[len(number):]  # 000501.state1 -> Speed Racer.state1
    return renames


def _platform_jobs(root: Path, folder: str, results, name: str, taken: dict, jobs: dict,
                   titles: dict | None = None, numbers: dict | None = None, places: dict | None = None) -> dict:
    """The kept game files of one folder under name, with the planned renames. results may be those of a
    planned merge (several folders): only folder's own files are taken here. titles: rom -> its name in the
    gamelist.xml, for files named only with a number (Merkliste 60). numbers: file -> the list number its name
    keeps or gets (workbench_numbers.kept_numbers). places: file -> the folder of its own below name it goes to
    (workbench_numbers.kept_subfolders, Merkliste 147)."""
    from rom_cleanup_workbench import marked_paths, rename_plan
    from workbench_db import _same_content, folder_path
    from workbench_gamelist import is_side_file
    from workbench_ports import is_start_file, ports_folder

    directory = folder_path(root, folder)
    marked = {_key(path) for path in marked_paths(results)}
    renames = {_key(entry.path): target.name for entry, target in rename_plan(results)[0]}
    files = _game_files(directory)
    ports = ports_folder(directory)
    if "/" in folder:  # sfc/Featured Games/sfc.cfg: a setting of that folder, of no use in the platform's
        stems = {name.casefold() for relative in files if PurePosixPath(relative).suffix.casefold() != ".cfg"
                 for name in (PurePosixPath(relative).stem, PurePosixPath(relative).name)}  # x.cfg, x.zip.cfg
        files = [relative for relative in files if not _folder_setting(relative, stems)]
    from workbench_enrich import is_arcade_folder

    # List numbers go, in a subfolder (top100) as in a platform folder (Handheld nes: 001 ... 500), Merkliste 92;
    # never in an arcade folder, where a number is a set's name (1942.zip).
    width = None if is_arcade_folder(name) or ports else list_number_width(
        relative for relative in files if "/" not in relative)
    if "/" in folder:  # a collection subfolder: only its list numbers go, no other number (# PT-BR #/1943 - ...)
        renames = {}
    if width:
        for relative in files:
            stripped = strip_list_number(relative, width) if "/" not in relative else relative
            if stripped != relative:
                renames[_key(directory / relative)] = stripped
    given = {_key(path): prefix for path, prefix in (numbers or {}).items()}
    for relative in files if given else ():  # the list numbers kept on request (Merkliste 146)
        key, own = _key(directory / relative), PurePosixPath(relative).name
        if key in given:
            renames[key] = own if own.startswith(given[key]) else given[key] + renames.get(key, own)
    for relative, renamed in planned_file_names(root, folder).items():  # by hand, F2 (Merkliste 94): wins
        if relative in files:
            renames[_key(directory / relative)] = PurePosixPath(renamed).name

    # In arcade folders a number is the set's name (1942.zip): MAME finds the game by it.
    numbered = {} if is_arcade_folder(name) or ports or not titles else numbered_renames(files, titles)
    for relative, renamed in numbered.items():
        renames.setdefault(_key(directory / relative), renamed)
    placed = {} if is_arcade_folder(name) or ports or not places else _placed_files(directory, files, results, places)
    names = {}
    for relative in files:
        if _key(directory / relative) in marked:
            continue
        destination = _without_initial(relative) if "/" in folder else relative
        if getattr(directory, "platform", None):
            destination = PurePosixPath(relative).name  # megaman/Mega Man.nes: into nes itself (Merkliste 68)
        if _key(directory / relative) in renames:
            destination = str(PurePosixPath(destination).with_name(renames[_key(directory / relative)]))
        if relative in placed:
            destination = f"{placed[relative]}/{destination}"
        owner = taken.get(f"{name}/{destination}".casefold())
        if owner is not None:
            if _same_content(directory / relative, owner[1]):
                names[relative] = destination  # the other folder brings the very same file
                continue
            if ports and not is_start_file(relative):
                continue  # data of a port two collections have: under another name no start file would find it
            if owner[0] != folder and is_side_file(destination):
                # a save game or setting of the same game from another folder: the newest one is taken,
                # never a second copy beside it (the emulator would read only one of them)
                names[relative] = destination
                if _mtime(directory / relative) > _mtime(owner[1]):
                    path = f"{name}/{destination}"
                    taken[path.casefold()] = (folder, directory / relative)
                    jobs[next(key for key in jobs if key.casefold() == path.casefold())] = Job(
                        path, folder, source=directory / relative)
                continue
            # Another folder's file of that name gets [folder]; one of this folder that differs only in
            # case (QIX and Qix, possible on Linux) gets [2]: Windows and SD cards cannot hold both.
            path = PurePosixPath(destination)
            # the folder's own name, never its path: gb/Featured Games gives "[Featured Games]"; a file of an
            # included collection the collection's name: "Zelda (USA) [Paket2].sfc" (Merkliste 50)
            label = _collision_label(folder) if owner[0] != folder else None
            number = 1 if label else 2
            while True:
                tag = label if number == 1 else (f"{label} {number}" if label else str(number))
                destination = str(path.with_name(f"{path.stem} [{tag}]{path.suffix}"))
                if f"{name}/{destination}".casefold() not in taken:
                    break
                number += 1
        path = f"{name}/{destination}"
        taken[path.casefold()] = (folder, directory / relative)
        jobs[path] = Job(path, folder, source=directory / relative)
        names[relative] = destination
    # A .cue or .m3u names the new files, whatever renamed them: the game's name for a number, a list number that
    # goes ("001 Game.cue" named "001 Game.bin", which was Game.bin) or stays, F2.
    moved = {PurePosixPath(old).name: PurePosixPath(new).name for old, new in names.items()
             if PurePosixPath(old).name != PurePosixPath(new).name}
    wrong = corrected_cues(directory, names)  # a .cue that names a file that is not there (Merkliste 185)
    for relative, destination in names.items() if moved or wrong else ():
        path = PurePosixPath(relative)
        if path.suffix.casefold() in _REFERENCING and jobs.get(f"{name}/{destination}") is not None:
            text = _renamed_references(directory / relative, moved | {
                named: PurePosixPath(names[file]).name for named, file in wrong.get(relative, {}).items()})
            if text is not None:
                jobs[f"{name}/{destination}"] = Job(f"{name}/{destination}", folder, directory / relative, text)
    return names


def corrected_cues(directory: Path, files) -> dict[str, dict[str, str]]:
    """.cue -> {the name it gives: the file beside it that is meant}, for the .cue among files (relative to
    directory) that name a file that is not there."""
    from concurrent.futures import ThreadPoolExecutor

    from workbench_profiles import cue_corrections

    cues = [file for file in files if PurePosixPath(file).suffix.casefold() == ".cue"]
    if not cues:
        return {}
    known = {file.casefold(): file for file in files}
    with ThreadPoolExecutor(max_workers=16) as pool:  # a network drive answers side by side (Merkliste 52)
        found = zip(cues, pool.map(lambda cue: cue_corrections(directory, cue, known), cues))
    return {cue: corrections for cue, corrections in found if corrections}


def _placed_files(directory: Path, files, results, places: dict) -> dict[str, str]:
    """The files of a folder that go into a folder of their own (Merkliste 147): the kept files of places with what
    belongs to them, the files a .cue or .m3u names, the others of a game folder, save games and settings."""
    from workbench_profiles import belonging

    given = {_key(path): folder for path, folder in places.items()}
    games = {_key(entry.path) for result in results for entry in result.keep + result.marked}
    placed = {relative: given[_key(directory / relative)] for relative in files if _key(directory / relative) in given}
    if not placed:
        return {}
    known = {relative.casefold(): relative for relative in files}
    beside: dict[tuple[str, str], str] = {}  # (folder, stem) -> its folder
    inside: dict[str, str] = {}  # a game's folder -> its folder
    for relative, folder in list(placed.items()):
        for other in belonging(directory, relative, known):
            if other.casefold() in known:
                placed[known[other.casefold()]] = folder
        path = PurePosixPath(_without_initial(relative))
        beside[str(PurePosixPath(relative).parent).casefold(), PurePosixPath(relative).stem.casefold()] = folder
        if len(path.parts) > 1:
            inside[str(PurePosixPath(relative).parent).casefold() + "/"] = folder
    for relative in files:
        if relative in placed or _key(directory / relative) in games:
            continue
        path = PurePosixPath(relative)
        parent, file = str(path.parent).casefold(), path.name.casefold()
        while "." in file:  # Title.state.auto, Title.srm
            file = file.rsplit(".", 1)[0]
            if (parent, file) in beside:
                placed[relative] = beside[parent, file]
                break
        else:
            folder = next((folder for start, folder in inside.items() if relative.casefold().startswith(start)), None)
            if folder is not None:
                placed[relative] = folder
    return placed


def _renamed_references(path: Path, renamed: dict[str, str]) -> str | None:
    """The text of a .cue or .m3u with the names of renamed files replaced; None if it names none of them or
    cannot be read."""
    from workbench_profiles import read_index_file

    data = read_index_file(path)  # a disc image under the wrong extension is copied as it is (Merkliste 95)
    if data is None:
        return None
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = data.decode("latin-1")
    lowered = text.casefold()
    named = [old for old in renamed if old.casefold() in lowered]
    if not named:
        return None
    for old in sorted(named, key=len, reverse=True):
        text = re.sub(re.escape(old), lambda _match, new=renamed[old]: new, text, flags=re.IGNORECASE)
    return text


def _collision_label(folder: str) -> str:
    """What a file of folder gets in its name where another folder's file has the same one."""
    from workbench_db import split_key

    source, plain = split_key(folder)
    return source if source is not None else PurePosixPath(plain).name


def _heirs(root: Path, results, members) -> dict[tuple[str, str], list[tuple[str, str]]]:
    """(folder, kept ROM) -> (folder, ROM) of the marked files of its game, casefolded: their media fill the
    categories it lacks (an identical copy that is not kept hands over its picture, also from another
    folder of a planned merge). members: the folders of the platform; a file in a folder of letters is known
    there with it (F/F1 Championship.zip in GBC official, Merkliste 148)."""
    from workbench_db import folder_key, folder_path

    directories = sorted(((folder_path(root, member), member) for member in members),
                         key=lambda item: len(Path(item[0]).parts), reverse=True)  # the nearest one first

    def place(path: Path) -> tuple[str, str]:
        for directory, member in directories:
            try:
                return member, path.relative_to(directory).as_posix().casefold()
            except ValueError:
                continue
        return folder_key(root, path.parent), path.name.casefold()

    heirs = {}
    for result in results:
        if result.keep and result.marked:
            heirs[place(result.keep[0].path)] = [place(entry.path) for entry in result.marked]
    return heirs


def _information_jobs(root: Path, collection, folder: str, name: str, names: dict, jobs: dict,
                      gamelists: dict, heirs: dict | None = None, missing: list | None = None,
                      stamps: "_Stamps | None" = None, numbers: dict | None = None,
                      plan_parts: dict | None = None) -> None:
    """The gamelist entries of the kept games and one medium per game and category, Knulli/Batocera form.
    plan_parts: takes the golden files that belong to another one's game (GoldenPlan.parts).
    stamps: the folders' listings, so that a medium is looked up without a question per file."""
    from collections import Counter

    from workbench_db import folder_path
    from workbench_export import _source_of
    from workbench_gamelist import is_side_file, title_of
    from workbench_ports import is_start_file, ports_folder

    from workbench_numbers import numbered_title

    stamps = stamps if stamps is not None else _Stamps()
    given = {_key(path): prefix for path, prefix in (numbers or {}).items()}
    info = collection.game_info(folder)
    ports = ports_folder(folder_path(root, folder))
    # ROMs are matched without case (a gamelist.xml may write Qix for QIX), except where two names differ
    # only in case (possible on Linux): those keep their own information and media.
    roms = [rom.removeprefix("./") for rom in (item["rom"] for item in info.values())]
    ambiguous = {key for counts in (Counter(name.casefold() for name in names), Counter(rom.casefold() for rom in roms))
                 for key, count in counts.items() if count > 1}

    def fold(name: str) -> str:
        return name if name.casefold() in ambiguous else name.casefold()

    renamed = {fold(relative): destination for relative, destination in names.items()}
    folded = {path.casefold(): path for path in jobs}  # media are compared without case, as on Windows
    others: dict[str, dict] = {}

    def by_rom(other: str) -> dict:
        if other not in others:
            others[other] = {rom.removeprefix("./").casefold(): item
                             for rom, item in collection.game_info(other).items()}
        return others[other]

    # The same file in another folder of a planned merge (0.24 deleted it when merging and kept its information
    # with this one): what it knows fills what this one lacks; if only it is known, its entry is taken.
    items = {fold(item["rom"].removeprefix("./")): item for item in info.values()}

    def hands_over(other: str, marked: str, own: str) -> bool:
        """A marked file whose information goes to the kept one: the same file in another folder, or any copy
        of the game in another collection (Merkliste 50: the own file lost to Paket2's, its entry stays)."""
        same = PurePosixPath(marked).name == PurePosixPath(own).name
        return other != folder and (same or _other_collection(other, folder))

    for (heir_folder, own), twins in (heirs or {}).items():
        if heir_folder == folder and own not in items:
            known = next((by_rom(other)[marked] for other, marked in twins
                          if hands_over(other, marked, own) and marked in by_rom(other)), None)
            if known is not None:
                items[own] = dict(known, rom=f"./{own}", media={})
    inherited = {own: [(other, marked, own) for other, marked in twins]  # ... and whose marked copies hand over to it
                 for (heir_folder, own), twins in (heirs or {}).items() if heir_folder == folder}
    if not ports:
        _one_entry_per_game(folder_path(root, folder), names, items, inherited, fold, plan_parts, name)
    for own, item in items.items():
        if item["kind"] not in ("game", "folder") or is_side_file(own):
            continue  # a save game or setting (Title.srm, 720.cfg) is copied, but is no game of its own
        if ports and not is_start_file(item["rom"].removeprefix("./")):
            continue  # the data of a port are copied, but only its start file is the game (Merkliste 144)
        rom = renamed.get(own)
        if rom is None:
            continue  # not kept (marked), or its file is gone
        entry = dict(item, rom=rom, media={})
        original = item["rom"].removeprefix("./")
        if (item.get("created") and "name" not in (item.get("edited") or set())
                and entry.get("name") == title_of(original) and rom != original):
            entry["name"] = title_of(rom)  # a name made from the file follows its new name: 0010 Title -> Title
        elif "name" not in (item.get("edited") or set()):
            entry["name"] = name_without_number(entry.get("name"), rom)  # 001 Super Mario Bros (Merkliste 93)
        prefix = given.get(_key(folder_path(root, folder) / original)) if given else None
        if prefix and "name" not in (item.get("edited") or set()) and PurePosixPath(rom).name.startswith(prefix):
            entry["name"] = numbered_title(entry.get("name"), prefix)  # the file keeps its number (Merkliste 146)
        media = {category: [(folder, path) for path in paths]
                 for category, paths in (item.get("media") or {}).items()}
        for other, marked, heir in inherited.get(own, []):
            twin = by_rom(other).get(marked) or {}
            for category, paths in (twin.get("media") or {}).items():
                media.setdefault(category, [(other, path) for path in paths])
            if hands_over(other, marked, heir):
                _fill_from_twin(entry, twin, _other_collection(other, folder))
        for category, paths in sorted(media.items()):
            found = next(((owner, path) for owner, path in paths
                          if stamps.stamp(_source_of(root, owner, path)) is not None), None)
            if found is None:
                if missing is not None and paths:  # a medium of another collection, say, on a drive not there now
                    missing.append((folder, rom, category, paths[0][1]))
                continue
            owner, original = found
            source = _source_of(root, owner, original)
            # All media of a platform in one folder, Media, under their own names: no tree of images,
            # downloaded_images, videos, wheel ... as the collection has it.
            relative = PurePosixPath(MEDIA_FOLDER, source.name)
            path = f"{name}/{relative}"
            number = 1
            while True:
                other = jobs.get(folded.get(path.casefold(), path))
                if other is None:
                    break
                if other.source == source:
                    path = other.path  # the same medium, perhaps named in another spelling
                    break
                number += 1  # another file of that name (images/x.png and wheel/x.png): x [2].png
                path = f"{name}/{relative.with_name(f'{relative.stem} [{number}]{relative.suffix}')}"
            jobs.setdefault(path, Job(path, folder, source=source))
            folded.setdefault(path.casefold(), path)
            entry["media"].setdefault(category, []).append(path.split("/", 1)[1])
        gamelists.setdefault(name, []).append((folder, entry))


def _one_entry_per_game(directory: Path, names: dict, items: dict, inherited: dict, fold, parts: dict | None,
                        name: str) -> None:
    """A game of several files has one entry (Merkliste 179): the .m3u, without one the .cue or .gdi. The files it
    names (the discs, their tracks) are copied with it and are no games; what their entries know fills the gaps
    of the game's. items: fold(file) -> its entry, and inherited: file -> its marked copies, both changed here;
    names: the kept files -> their golden names."""
    from workbench_profiles import games_parts

    for game, files in games_parts(directory, names).items():
        head = items.get(fold(game))
        for file in files:
            if parts is not None:
                parts[f"{name}/{names[file]}"] = f"{name}/{names[game]}"
            inherited.setdefault(game.casefold(), []).extend(inherited.pop(file.casefold(), []))
            part = items.pop(fold(file), None)
            if part is None or part["kind"] != "game":
                continue
            if head is None:  # only the disc is known: its entry becomes the game's
                head = dict(part, rom=f"./{game}")
            elif head["kind"] == "game":
                head = dict(head, media=dict(head.get("media") or {}))
                _fill_from_twin(head, part)
                for category, paths in (part.get("media") or {}).items():
                    head["media"].setdefault(category, paths)
        if head is not None:
            items[fold(game)] = head


def _one_entry_per_file(entries: list[dict]) -> list[dict]:
    """The entries of a golden folder, one per file: the very same file in two folders of a merge (mame and
    mame/MAME) brought one each. A real entry goes before an empty one (whose name is only the file name);
    the other fills what it lacks and adds media of other categories."""
    groups: dict[str, list[dict]] = {}
    for entry in entries:
        groups.setdefault(entry["rom"], []).append(entry)
    result = []
    for group in groups.values():
        group.sort(key=lambda item: bool(item.get("created")))  # stable: otherwise in the order of the folders
        entry = dict(group[0], media=dict(group[0].get("media") or {}))
        for other in group[1:]:
            _fill_from_twin(entry, other)
            for category, paths in (other.get("media") or {}).items():
                entry["media"].setdefault(category, paths)
        result.append(entry)
    return result


def _distinct_names(entries: list[dict], folder: str = "") -> list[dict]:
    """Several games of a golden folder with the same name: each whose file says otherwise is named after its
    file. A scraper or another collection named four different Angry Birds "Angry Birds 2" and four hacks
    "Destiny of an Emperor"; then "Angry Bird 3" and "Destiny of an Emperor - Rise of Lu Bu V2" tell them apart.
    A name edited by hand stays, and so does one the file name agrees with apart from punctuation ("Shinobi III :
    Return of the Ninja Master" for Shinobi III - Return of the Ninja Master.zip); a file name of only digits
    (000592.chd, a disc) says nothing. Not in arcade folders: there a file name is a short name (matrim.zip).

    Before that, a name that is the file's own name behind its first letter ("A AETHER FIGHTER" for AETHER
    FIGHTER.NES, from a gamelist sorted by letter) loses the letter (Merkliste 27), unless edited by hand."""
    from rom_cleanup_workbench import game_key

    from workbench_enrich import is_arcade_folder
    from workbench_gamelist import title_of

    def plain(text: str) -> str:
        return re.sub(r"[^\w]", "", game_key(text))

    for entry in entries:
        name = entry.get("name") or ""
        match = re.fullmatch(r"(\w) +(.+)", name.strip())
        if match is None or "name" in (entry.get("edited") or set()):
            continue
        title = title_of(PurePosixPath(entry.get("rom") or "").name)
        if (title[:1].casefold() == match.group(1).casefold() and plain(match.group(2))
                and plain(match.group(2)) == plain(title)):
            entry["name"] = match.group(2)
    if folder and is_arcade_folder(folder):
        return entries

    by_name: dict[str, list[dict]] = {}
    for entry in entries:
        if entry.get("kind", "game") == "game" and entry.get("name"):
            by_name.setdefault(game_key(entry["name"]), []).append(entry)
    for alike in by_name.values():
        if len(alike) < 2:
            continue
        for entry in alike:
            title = title_of(PurePosixPath(entry["rom"]).name)
            if ("name" in (entry.get("edited") or set()) or not any(char.isalpha() for char in title)
                    or plain(title) == plain(entry["name"])):
                continue
            entry["name"] = title
    return entries


def _other_collection(folder: str, other: str) -> bool:
    """The two folders belong to different collections (the own one or an included one)."""
    from workbench_db import split_key

    return split_key(folder)[0] != split_key(other)[0]


def _fill_from_twin(entry: dict, twin: dict, enrich: bool = False) -> None:
    """A marked copy of the game hands over what the kept file's entry lacks; favorite, play count and play
    time take the larger value (as merging two platforms did in 0.24).
    enrich: a copy in another collection (Merkliste 50) hands over by the rules of enriching as well: its
    changes by hand win, and its longer description replaces a shorter one not changed by hand."""
    from workbench_enrich import LONGER_WINS
    from workbench_gamelist import COLUMNS

    if twin.get("kind") != "game":
        return
    if entry.get("created") and not twin.get("created"):
        entry["name"] = None  # an empty entry's name is only the file name: the twin's real one counts
        entry["created"] = 0
    edited, twin_edited = set(entry.get("edited") or ()), set(twin.get("edited") or ())
    for column in COLUMNS:
        mine, theirs = entry.get(column), twin.get(column)
        if column in ("favorite", "playcount", "playtime", "last_played"):
            values = [value for value in (mine, theirs) if value is not None]
            entry[column] = max(values) if values else None
        elif mine in (None, "") and theirs not in (None, ""):
            entry[column] = theirs
        elif not enrich or column in edited or theirs in (None, ""):
            continue
        elif column in twin_edited or (column in LONGER_WINS and len(str(theirs).strip()) > len(str(mine).strip())):
            entry[column] = theirs
    if enrich and twin_edited - edited:
        entry["edited"] = edited | twin_edited  # still marked as changed by hand (✎) where it shows


def _whole_folder_jobs(root: Path, folder: str, jobs: dict) -> str:
    """A folder marked "no games" (bios, say): every file, without hidden ones. One of an included collection
    goes under its own name (+Handheld|bios into bios: "|" is no name on Windows); a file the own folder of
    that name has too stays the own one. Returns the folder's name in the golden copy."""
    from workbench_db import folder_path, split_key

    source, name = split_key(folder)
    directory = folder_path(root, folder)
    for current, folders, files in os.walk(directory):
        folders[:] = sorted(name for name in folders if not name.startswith("."))
        for file in sorted(files):
            if file.startswith("."):
                continue
            path = f"{name}/{(Path(current) / file).relative_to(directory).as_posix()}"
            if source is not None and path in jobs:
                continue
            jobs[path] = Job(path, folder, source=Path(current) / file)
    return name


def _daphne_list_job(name: str, jobs: dict) -> None:
    """The gamelist.xml of a folder with Daphne's games (ace.daphne) goes without the games that are not there and
    names each only once (Merkliste 315); the rest stays word for word. Its source stays the collection's list."""
    job = jobs.get(f"{name}/gamelist.xml")
    if job is None or job.source is None:
        return
    there = set()  # every file and folder of the golden folder, as an entry names it
    for path in jobs:
        if path.startswith(f"{name}/"):
            rest = PurePosixPath(path.split("/", 1)[1].casefold())
            there.update((str(rest), *map(str, rest.parents)))
    if not any("/" not in path and path.endswith(".daphne") for path in there):
        return
    try:
        text = job.source.read_text(encoding="utf-8-sig")  # one kind of line end, as _compare reads it
    except (OSError, UnicodeDecodeError):
        return  # it goes as it is
    cleaned = _without_missing_games(text, there)
    if cleaned != text:
        job.text = cleaned


def _without_missing_games(text: str, there: set[str]) -> str:
    """The gamelist.xml without the entries of games not in there (paths, casefolded); of several for one game the
    last stays, the one EmulationStation shows. An entry without a path of its own folder is left alone."""
    from html import unescape

    pattern = re.compile(r"[ \t]*<game(?:\s[^>]*)?>.*?</game>[ \t]*\n?", re.DOTALL)
    comments = [match.span() for match in re.finditer(r"<!--.*?-->", text, re.DOTALL)]
    found = []  # (start, end, path)
    for match in pattern.finditer(text):
        path = re.search(r"<path>\s*(.*?)\s*</path>", match[0], re.DOTALL)
        path = unescape(path[1]).replace("\\", "/").removeprefix("./").rstrip("/").casefold() if path else ""
        if path and not path.startswith(("/", "~")) and ":" not in path \
                and not any(start < match.end() and match.start() < end for start, end in comments):
            found.append((*match.span(), path))
    last = {path: start for start, _end, path in found}
    for start, end, path in reversed(found):
        if path not in there or last[path] != start:
            text = text[:start] + text[end:]
    return text


DONOR_MEDIA_FOLDER = "Donor Media"  # in the game repository: media enriching took from another collection
SCRAPED_FOLDER = "Scraped"  # in the game repository: media a scraper put into the golden copy, kept for its builds


@dataclass
class TakeBack:
    """What take_back_scraped found in the golden copy and put into the database."""

    folders: list = field(default_factory=list)  # golden folders a scraper added something to
    games: int = 0
    fields: int = 0
    media: int = 0
    errors: list = field(default_factory=list)


def scraped_folders(root: Path) -> list[str]:
    """The golden folders whose gamelist.xml changed since the golden copy wrote it: a scraper such as ARRM or
    Skraper added to it. One look at each gamelist.xml; reads nothing else."""
    from workbench_db import Collection

    golden = golden_folder(root)
    if golden is None:
        return []
    with Collection(root) as collection:
        files = collection.golden_files()
    changed = []
    for path, (_folder, source, size, mtime) in sorted(files.items()):
        if source != GAMELIST:
            continue
        stamp = _stamp(golden / path)
        if stamp is not None and stamp != (size, mtime):
            changed.append(path.split("/", 1)[0])
    return changed


FOLDER_TIMES = "golden_folder_times"  # stamps table: the golden copy's folders and their times after its last build


def _walk_golden(golden: Path, names) -> dict[str, list[str]]:
    """Every file in these folders of the golden copy (folder -> paths in it), listed side by side: on the NAS
    6 to 10 s for a very large golden copy (Merkliste 127)."""
    from concurrent.futures import ThreadPoolExecutor

    def listing(folder: str) -> tuple[list, list]:
        files, folders = [], []
        try:
            with os.scandir(folder) as found:
                for entry in found:
                    if not entry.name.startswith("."):
                        (folders if entry.is_dir() else files).append(entry.path)
        except OSError:
            pass
        return files, folders

    result: dict[str, list[str]] = {name: [] for name in names}
    pending = [(name, str(golden / name)) for name in names]
    with ThreadPoolExecutor(max_workers=_THREADS) as pool:
        while pending:
            below = []
            for (name, _folder), (files, folders) in zip(pending, pool.map(lambda item: listing(item[1]), pending)):
                start = len(str(golden / name)) + 1
                result[name] += [file[start:].replace("\\", "/") for file in files]
                below += [(name, folder) for folder in folders]
            pending = below
    return result


def _folder_times(folders) -> dict[str, int | None]:
    from concurrent.futures import ThreadPoolExecutor

    def changed(folder: str) -> int | None:
        try:
            return os.stat(folder).st_mtime_ns
        except OSError:
            return None

    folders = sorted(folders)
    with ThreadPoolExecutor(max_workers=_THREADS) as pool:
        return dict(zip(folders, pool.map(changed, folders)))


def _save_folder_times(golden: Path, collection) -> None:
    """The times of the golden copy's folders after a build: its page sees by them where a file was added."""
    folders = {name for path in collection.golden_files() for name in map(str, PurePosixPath(path).parents)} - {"."}
    times = _folder_times(str(golden / folder) for folder in folders)
    collection.set_stamp(FOLDER_TIMES, json.dumps({folder: times[str(golden / folder)] for folder in sorted(folders)}))


def _changed_folders(golden: Path, collection) -> list[str]:
    """The platform folders of the golden copy in which a file came or went since its last build."""
    saved = collection.stamp(FOLDER_TIMES)
    if saved is None:
        return []  # built by an older version: the next F12 looks into every folder
    saved = json.loads(saved)
    times = _folder_times(str(golden / folder) for folder in saved)
    return sorted({folder.split("/", 1)[0] for folder, time in saved.items() if times[str(golden / folder)] != time})


def new_media(root: Path, quick: bool = False) -> list[tuple]:
    """Media a scraper put into the golden copy without naming them in a gamelist.xml (Merkliste 127):
    [(golden folder, platform folder, rom, category, path in the golden folder)], as enriching takes a folder of
    only media: by the game's name, only a category the game has none of. Writes nothing.
    quick: looks only into folders changed since the last build (for the page); else into all of them."""
    from workbench_db import Collection
    from workbench_gamelist import MEDIA_EXTENSIONS, find_media

    golden = golden_folder(root)
    if golden is None:
        return []
    result = []
    with Collection(root) as collection:
        files = collection.golden_files()
        own: dict[str, dict[str, tuple]] = {}
        for path, listed in files.items():
            name, _, rest = path.partition("/")
            own.setdefault(name, {})[rest] = listed
        names = _changed_folders(golden, collection) if quick else sorted(own)
        roms = SourceRoms(root)
        infos: dict[str, dict] = {}
        for name, found in sorted(_walk_golden(golden, [name for name in names if name in own]).items()):
            known = {rest.casefold() for rest in own[name]}
            if not any("/" in rest and rest.casefold() not in known
                       and PurePosixPath(rest).suffix.casefold() in MEDIA_EXTENSIONS for rest in found):
                continue
            points = _points_by_rom(golden / name / "gamelist.xml")
            if points is None:
                continue  # no games here (bios, themes), or not readable
            games = _games_among([rest for rest, listed in own[name].items() if listed[1] != GAMELIST
                                  and not rest.startswith(f"{MEDIA_FOLDER}/")], True, points)
            media = find_media(golden / name, games, known_paths=own[name], strict=True)
            have: dict[tuple, set] = {}
            for relative, category, path, _stamp_of in media.assigned + media.equivalent:
                folder, source = own[name].get(relative, ("", ""))[:2]
                rom = roms.rom(folder, source)
                if path.casefold() in known or rom is None:
                    continue
                if folder not in infos:
                    infos[folder] = collection.game_info(folder)
                ours = infos[folder].get(rom) or {}
                kinds = have.setdefault((folder, rom), set((ours.get("media") or {}).keys()))
                if ours.get("kind") == "no_game" or category is None or category in kinds:
                    continue
                kinds.add(category)
                result.append((name, folder, rom, category, path))
    return result


def _take_back_media(root: Path, golden: Path, store: Path, outcome: TakeBack, counted: set) -> None:
    """The media of new_media go into the database, kept in the repository's Scraped folder."""
    from workbench_db import Collection
    from workbench_enrich import DONOR

    found: dict[str, dict[tuple, list]] = {}
    for name, folder, rom, category, path in new_media(root):
        found.setdefault(name, {}).setdefault((folder, rom), []).append((category, path))
    if not found:
        return
    with Collection(root) as collection:
        for name, games in found.items():
            with collection._db:
                for (folder, rom), media in games.items():
                    taken = []
                    for category, path in media:
                        kept = _keep_scraped(golden / name / path, store / name / path, f"{name}/{path}", outcome)
                        if kept is not None:
                            taken.append((category, kept))
                    if taken:
                        collection.enrich(folder, rom, {}, None, taken, f"{GOLDEN_FOLDER}/{name}/{media[0][1]}",
                                          origin=DONOR)
                        counted.add((folder, rom))
                        outcome.media += len(taken)
                        if name not in outcome.folders:
                            outcome.folders.append(name)


def _keep_scraped(file: Path, kept: Path, shown: str, outcome: TakeBack) -> str | None:
    """A scraper's medium copied into the Scraped folder; None if it is gone or cannot be copied."""
    try:
        if not file.is_file():
            return None
        if _stamp(kept) != _stamp(file):
            kept.parent.mkdir(parents=True, exist_ok=True)
            copy_whole(file, kept)
    except OSError as error:
        outcome.errors.append(f"{shown}: {error}")
        return None
    return str(kept.absolute())


def take_back_scraped(root: Path, folders: list[str] | None = None) -> TakeBack:
    """What a scraper added to the golden copy's gamelist.xml files goes into the database, as enriching (i)
    from another collection does: only empty fields, never one changed by hand (e), media only of a category
    the game has none of. Those media are kept in the game repository's Scraped folder, so that every later
    build of the golden copy has them. The collection is only read; the golden copy is not changed here (the
    next build writes its gamelist.xml anew, with what was taken back). Media no gamelist.xml names are taken
    by the game's name (new_media)."""
    from workbench_db import Collection, repository_of
    from workbench_enrich import DONOR, PERSONAL
    from workbench_gamelist import COLUMNS

    root = Path(root)
    outcome = TakeBack()
    golden, repository = golden_folder(root), repository_of(root)
    if golden is None or repository is None:
        return outcome
    folders = scraped_folders(root) if folders is None else folders
    store = repository.folder / SCRAPED_FOLDER
    counted: set[tuple] = set()  # (platform folder, rom)
    with Collection(root) as collection:
        files = collection.golden_files()
        roms = SourceRoms(root)
        infos: dict[str, dict] = {}
        for name in folders:
            entries = _read_entries(golden / name / "gamelist.xml")
            if not entries:
                continue
            outcome.folders.append(name)
            with collection._db:  # one transaction per folder: on a network drive every commit costs time
                for relative, (scraped, media) in sorted(entries.items()):
                    listed = files.get(f"{name}/{relative}")
                    if listed is None or listed[1] == GAMELIST:
                        continue  # not a file of ours (or the scraper's own): nothing to join it to
                    folder = listed[0]
                    rom = roms.rom(folder, listed[1])
                    if rom is None:
                        continue
                    if folder not in infos:
                        infos[folder] = collection.game_info(folder)
                    ours = infos[folder].get(rom) or {}
                    if ours.get("kind") == "no_game":
                        continue
                    edited = ours.get("edited") or set()
                    values = {}
                    for column in COLUMNS:
                        if column in PERSONAL or column in edited:
                            continue
                        mine = None if column == "name" and ours.get("created") else ours.get(column)
                        value = scraped.get(column)
                        if value not in (None, "") and mine in (None, ""):
                            values[column] = value
                    have = set((ours.get("media") or {}).keys())
                    taken = []
                    for category, paths in sorted(media.items()):
                        if category in have:
                            continue
                        path = paths[0].removeprefix("./")
                        if files.get(f"{name}/{path}") is not None:
                            continue  # a medium the golden copy wrote itself: already known
                        kept = _keep_scraped(golden / name / path, store / name / path, f"{name}/{path}", outcome)
                        if kept is not None:
                            taken.append((category, kept))
                    if values or taken:
                        collection.enrich(folder, rom, values, None, taken, f"{GOLDEN_FOLDER}/{name}/{relative}",
                                          origin=DONOR)
                        counted.add((folder, rom))
                        outcome.fields += len(values)
                        outcome.media += len(taken)
    _take_back_media(root, golden, store, outcome, counted)  # after the gamelist.xml files: they name more
    outcome.games = len(counted)
    return outcome


def golden_plan(root: Path, config, progress=None, scan: bool = False, scanning=None,
                comparing=None, filling=None) -> GoldenPlan:
    """What updating the golden copy does; reads the collection, writes nothing there (only the database).
    progress(platform, number, count) counts the platforms. scan: platforms never scanned or changed since
    their scan are scanned first (quickly: only what changed), rather than left as their golden copy is;
    scanning(platform, number, count, done, total) reports that. comparing(done, total) counts the files
    compared with the golden copy at the end; filling, like progress, the platforms of the collections only for
    information and media (without it progress counts them). golden_progress makes one bar of them all."""
    from translations import tr
    from workbench_db import (
        CHANGED, NO_GAMES, NO_GAMES_STATES, NOT_SCANNED, Collection, _inside, folder_path, golden_target,
        open_platform, overview, scan_all, with_own_settings,
    )
    from workbench_gamelist import build_gamelist
    from workbench_ports import ports_folder

    root = Path(root)
    golden = golden_folder(root)
    if golden is None:
        plan = GoldenPlan(root, root)
        plan.problem = tr("repository.missing", roms=root)
        return plan
    plan = GoldenPlan(root, golden)
    if _inside(golden, root) or _inside(root, golden):
        plan.problem = tr("golden.inside", golden=str(golden), roms=str(root))
        return plan
    if scan:  # what a scraper (ARRM, Skraper) added to the golden copy goes into the database first
        plan.taken_back = take_back_scraped(root)
    rows = overview(root, config)
    if scan:  # what is not current (never scanned, changed since) is scanned first, as "scan all" would
        stale = [row.folder for row in rows if row.state in (NOT_SCANNED, CHANGED) and not row.parent
                 and not row.merged_into and (row.has_games or row.sources)]
        for number, folder in enumerate(stale, 1):
            scan_all(root, config=config, only=folder, progress=None if scanning is None else (
                lambda platform, _number, _count, done, total, number=number: scanning(
                    platform, number, len(stale), done, total)))
        if stale:
            rows = overview(root, config)
        # A collection only for information and media gives what is new in it or for new games (Merkliste 54).
        from translations import tr as _tr
        from workbench_enrich import enrich_from_donors, enrich_within

        plan.enriched = enrich_from_donors(root, config, filling or progress)
        within = enrich_within(root, config, filling or progress)  # the arcade folders among themselves (Merkliste 69)
        if within:
            plan.enriched.append((_tr("golden.within"), within))
    with Collection(root) as collection:
        plan.to_keep = collection.donor_media_to_keep()
    jobs: dict[str, Job] = {}
    taken: dict[str, tuple] = {}
    gamelists: dict[str, list] = {}
    built: set[str] = set()
    stamps = _Stamps()  # one listing per folder for the whole planning (media sources, then the compare)
    # The folder of the standard name first: its files keep their names where two share a golden folder.
    # A folder that goes into another (planned merge) is built with that one, as one platform.
    left_out = {row.folder for row in rows if row.parent and not row.merged_into}  # what they had there goes
    rows = [row for row in rows if not row.merged_into and not row.parent]  # a subfolder left out stays out
    rows.sort(key=lambda row: (row.folder != row.system, row.folder.casefold()))
    members_of = {row.folder: (row.folder, *row.sources) for row in rows}
    with Collection(root) as collection:
        own_files = collection.golden_files()
        # folders of ports an earlier version put loose into it: now they go there as they are (Merkliste 144)
        left_out |= {folder for folder in {listed[0] for listed in own_files.values()}
                     if "/" in folder and ports_folder(folder_path(root, folder).parent)}
        plan.away = [(name, folder) for name, folder in collection.sources() if not folder.is_dir()]
        settled = _settled(collection, root, golden, config, rows, own_files)
        for row in rows:
            if row.folder in settled:
                plan.platforms += [(folder, golden_target(row)) for folder in (row.folder, *row.sources)]
        plan.whole = not settled
        rows = [row for row in rows if row.folder not in settled]
        # What the planning asks the network drive, read beforehand and side by side (Merkliste 52): the game
        # files of every folder and the folders of their media.
        members = [folder for row in rows if row.state not in NO_GAMES_STATES for folder in (row.folder, *row.sources)]
        media_folders = collection.media_folders(members)
    global _walks
    _walks = _read_walks(folder_path(root, folder) for folder in members)
    stamps.prefetch(media_folders)
    try:
        _plan_rows(plan, root, config, rows, progress, jobs, taken, gamelists, built, stamps)
    finally:
        _walks = None
    for name, entries in sorted(gamelists.items()):
        path = f"{name}/gamelist.xml"
        jobs[path] = Job(path, entries[0][0], text=build_gamelist(_distinct_names(_one_entry_per_file(
            [entry for _folder, entry in entries]), name), None, name))
    _compare(plan, jobs, own_files, built | left_out, comparing, stamps)
    plan.current += sum(1 for folder, *_file in own_files.values() if folder in {
        folder for name in settled for folder in members_of[name]})
    plan.free = _free_space(golden)
    if plan.free is not None and plan.needed > plan.free:
        plan.problem = tr("golden.no_space", needed=megabytes(plan.needed), free=megabytes(plan.free))
    if scan and plan.problem is None and not plan.has_work() and golden.is_dir():
        run_golden(plan)  # writes no file: notes that every platform is up to date now
    return plan


LAYOUT = "1"  # raise it when the program writes other names or other gamelist.xml files: F12 then looks everywhere
PROGRAM = "golden_layout"  # stamps table: the LAYOUT with which every platform was looked at last


def _settled(collection, root: Path, golden: Path, config, rows, own_files: dict) -> set[str]:
    """The platforms F12 need not look at (Merkliste 243): up to date by the database, no file came or went in their
    folder of the golden copy, no scraper wrote there, and none of the others shares it. None where nothing is out
    of date, after an update that writes something else (LAYOUT) or of a golden copy from an older version: then every file is compared,
    which also finds what changed there without leaving a trace."""
    from workbench_db import NO_GAMES, OMITTED, daphne_folder, folder_path, golden_state, golden_target

    if collection.stamp(FOLDER_TIMES) is None or collection.stamp(PROGRAM) != LAYOUT:
        return set()
    states = {row.folder: golden_state(collection, row, config) for row in rows}
    current = {folder for row in rows if states[row.folder] == GOLDEN_CURRENT for folder in (row.folder, *row.sources)}
    places: dict[str, set] = {}  # platform folder -> the golden folders its files lie in
    for path, listed in own_files.items():
        places.setdefault(listed[0], set()).add(path.partition("/")[0].casefold())
    whole = {row.folder for row in rows if row.state == NO_GAMES or (  # copied as they are, always looked at
        not row.has_games and daphne_folder(folder_path(root, row.folder)))}
    touched = {name.casefold() for name in (*_changed_folders(golden, collection), *scraped_folders(root))}
    if not touched and not any(state in (GOLDEN_MISSING, GOLDEN_OUTDATED) for state in states.values()) \
            and not places.keys() - current - whole:
        return set()
    busy = touched | {name for folder, names in places.items() if folder not in current for name in names}
    wanted = {golden_target(row).casefold() for row in rows if row.folder in current} - busy
    for row in rows:
        target = golden_target(row).casefold()
        if row.folder in current or target in busy or target not in wanted:
            continue
        # An empty folder of the same system in an included collection brings nothing, and nothing in the golden
        # copy comes from it: it must not have the platform looked at every time (user test 2026-12-30).
        # The same goes for a folder left out by hand, once nothing of it lies there any more.
        if row.folder in places or row.state != OMITTED and (
                row.folder in whole or row.has_games or row.sources or _real_game_files(folder_path(root, row.folder))):
            busy.add(target)
    return {row.folder for row in rows if row.folder in current and golden_target(row).casefold() not in busy
            and not any(places.get(folder, set()) & busy for folder in (row.folder, *row.sources))}


def _plan_rows(plan: GoldenPlan, root: Path, config, rows, progress, jobs: dict, taken: dict, gamelists: dict,
               built: set, stamps: "_Stamps") -> None:
    """The jobs of every platform (golden_plan's main part)."""
    from workbench_db import (
        CHANGED, NO_GAMES, NOT_SCANNED, OMITTED, Collection, daphne_folder, folder_path, golden_target,
        open_platform, with_own_settings,
    )
    from workbench_numbers import kept_numbers, kept_subfolders

    # Only what holds games is counted: a collection can have many times as many folders without any, looked at
    # quickly every time, and "5 of 194" read as if F12 went through every platform (Merkliste 309).
    counted = [row for row in rows if row.state not in (OMITTED, NO_GAMES) and (row.holds_games or row.games)]
    number = 0
    whole: set[str] = set()  # the golden folders that go as they are
    for row in rows:
        if number < len(counted) and row is counted[number]:
            number += 1
            if progress:
                progress(row.folder, number, len(counted))
        if row.state == OMITTED:  # left out (Merkliste 64): what an earlier build copied of it goes
            built.add(row.folder)
            continue
        if row.state == NO_GAMES or (not row.has_games and daphne_folder(folder_path(root, row.folder))):
            # bios as it is; Daphne's games are folders with their ROMs in roms/ and a gamelist.xml that
            # names the folders: the folder goes as it is too (Merkliste 90)
            plan.platforms.append((row.folder, _whole_folder_jobs(root, row.folder, jobs)))
            built.add(row.folder)
            whole.add(plan.platforms[-1][1])
            continue
        if not row.has_games and not row.sources and not _real_game_files(folder_path(root, row.folder)):
            # an empty folder or only side files: nothing to copy (game folders such as DOS's count). What an
            # earlier build copied of it goes (easyrpg with only its Scan_for_new_games script, Merkliste 45).
            built.add(row.folder)
            continue
        members = [row.folder, *row.sources]
        if row.state == NOT_SCANNED:
            plan.not_scanned += members
            continue
        if row.state == CHANGED:
            plan.changed += members
            continue
        name = golden_target(row)
        with Collection(root) as collection:
            effective = with_own_settings(config, collection.own_config(row.folder))
        results = open_platform(root, folder_path(root, row.folder), effective)
        heirs = _heirs(root, results, members)
        numbers, places = kept_numbers(root, results), kept_subfolders(root, results)
        for folder in members:
            with Collection(root) as collection:
                titles = collection.game_names(folder)
            names = _platform_jobs(root, folder, results, name, taken, jobs, titles, numbers, places)
            with Collection(root) as collection:
                _information_jobs(root, collection, folder, name, names, jobs, gamelists, heirs, plan.missing, stamps,
                                  numbers, plan.parts)
            plan.platforms.append((folder, name))
            built.add(folder)
        with Collection(root) as collection:
            plan.keys[row.folder] = collection.members_golden_key(row.folder, effective)
    for name in whole:
        _daphne_list_job(name, jobs)


class _Stamps:
    """Size and time of files, read a whole folder at a time: on a network drive one question per folder
    instead of one per file (Merkliste 19: 2 ms a file on the NAS, a folder some 35 times faster)."""

    def __init__(self):
        self._folders: dict[str, dict | None] = {}
        self._fold = os.path.normcase("A") == "a"  # Windows: names without case, as the file system

    def _key(self, name: str) -> str:
        return name.casefold() if self._fold else name

    def _list(self, folder: str) -> dict | None:
        found: dict | None = {}
        try:
            with os.scandir(folder) as entries:
                for entry in entries:
                    try:
                        if entry.is_file():
                            status = entry.stat()  # Windows: from the folder's listing, no extra question
                            found[self._key(entry.name)] = (status.st_size, status.st_mtime_ns)
                    except OSError:
                        continue
        except OSError:
            found = None  # no such folder (yet)
        return found

    def prefetch(self, folders) -> None:
        """Lists the folders not listed yet side by side (Merkliste 52): a network drive answers several
        questions at once almost as fast as one, and one after the other they took most of an F12's time."""
        from concurrent.futures import ThreadPoolExecutor

        wanted = sorted({str(folder) for folder in folders} - set(self._folders))
        if not wanted:
            return
        with ThreadPoolExecutor(max_workers=_THREADS) as pool:
            for folder, found in zip(wanted, pool.map(self._list, wanted)):
                self._folders[folder] = found

    def stamp(self, path: Path) -> tuple[int, int] | None:
        folder = str(path.parent)
        if folder not in self._folders:
            self._folders[folder] = self._list(folder)
        known = self._folders[folder]
        return None if known is None else known.get(self._key(path.name))

    def same(self, source: Path, target: Path) -> bool:
        """As _same_stamp, from the folders' listings."""
        first, second = self.stamp(source), self.stamp(target)
        return first is not None and second is not None and first[0] == second[0] and             abs(first[1] - second[1]) <= 2_000_000_000


def _compare(plan: GoldenPlan, jobs: dict, own_files: dict, built: set, progress=None,
             stamps: "_Stamps | None" = None) -> None:
    """Sorts the wanted files into new or changed (jobs), current, and ours no longer wanted (deletions).
    progress(done, total) counts the files; stamps: the folders' listings the planning read already."""
    from workbench_db import Collection, folder_path, source_unreachable

    with Collection(plan.root):
        pass  # the included collections are known (folder_path, source_unreachable)
    stamps = stamps if stamps is not None else _Stamps()
    folders: dict[str, bool] = {}
    stamps.prefetch({(plan.golden / path).parent for path in jobs}
                    | {job.source.parent for job in jobs.values() if job.text is None and job.source is not None})

    def is_folder(folder: str) -> bool:
        if folder not in folders:
            folders[folder] = folder_path(plan.root, folder).is_dir()
        return folders[folder]

    total = len(jobs)
    for done, (path, job) in enumerate(sorted(jobs.items()), 1):
        if progress and (done % 500 == 0 or done == total):
            progress(done, total)
        target = plan.golden / path
        on_disk = stamps.stamp(target)
        listed = own_files.get(path)
        if on_disk is not None and listed is None:
            if job.text is None and stamps.same(job.source, target):
                plan.adopted.append(job)  # a scraper's medium, taken back: the very file, now one of ours
                plan.current += 1
                continue
            if job.text is not None and _holds(target, job.text):
                plan.adopted.append(job)  # written by a build that was killed before it noted the file
                plan.current += 1
                continue
            if job.text is not None or not _cut_copy(job.source, target):
                plan.skipped.append((path, "foreign"))  # not written by us: never replaced
                continue
        if listed is not None and listed[0] not in built and is_folder(listed[0]):
            continue  # it belongs to a platform left alone (changed, not scanned): it stays as it is
        if on_disk is not None and listed is not None and on_disk == (listed[2], listed[3]):
            if job.text is not None:
                try:
                    if target.read_text(encoding="utf-8") == job.text:
                        plan.current += 1
                        continue
                except (OSError, UnicodeDecodeError):
                    pass
            elif listed[1] == _source_key(plan.root, job.source) and stamps.same(job.source, target):
                plan.current += 1
                continue
        plan.jobs.append(job)
        known = stamps.stamp(job.source) if job.text is None and job.source is not None else None
        plan.needed += known[0] if known is not None else job.size()  # from the listing: no question per file
    # once per folder: asked for every file, a network drive took minutes with the bar at its end (Merkliste 314)
    away = {folder for folder in {listed[0] for listed in own_files.values()} if source_unreachable(plan.root, folder)}
    for path, (folder, _source, _size, _mtime) in sorted(own_files.items()):
        if path in jobs:
            continue
        if folder in away:
            continue  # from an included collection that cannot be reached now: it stays
        if folder in built or not is_folder(folder):
            plan.deletions.append(path)


def _holds(path: Path, text: str) -> bool:
    try:
        return path.read_bytes() == text.encode("utf-8")
    except OSError:
        return False


def _source_key(root: Path, source: Path) -> str:
    """The source of a golden file as the database keeps it: relative to the roms folder, else whole. As
    Path.relative_to, by the strings (120,000 calls of relative_to took some 9 s of an F12, Merkliste 52)."""
    text, base = str(source), str(root)
    if os.path.normcase(text[:len(base)]) == os.path.normcase(base) and len(text) > len(base) and text[len(base)] in "\\/":
        return text[len(base) + 1:].replace(os.sep, "/")
    if text == base:
        return "."
    return text


class SourceRoms:
    """_source_key's way back: the game's file in its platform folder, as the database names it. The files of an
    included collection are kept with their whole path, those of a mixed folder with the real folder's
    (Merkliste 139)."""

    def __init__(self, root: Path):
        self.root = Path(root)
        self._bases: dict[str, str] = {}

    def rom(self, folder: str | None, source: str) -> str | None:
        """None if the file does not lie in that folder. Needs the collections known (inside Collection(root))."""
        from workbench_db import folder_path

        if not folder or not source:
            return None
        if source.startswith(folder + "/"):
            return source[len(folder) + 1:]
        if folder not in self._bases:
            self._bases[folder] = _source_key(self.root, Path(str(folder_path(self.root, folder))))
        base = self._bases[folder]
        if os.path.normcase(source[:len(base)]) == os.path.normcase(base) and source[len(base):len(base) + 1] in ("/", "\\"):
            return source[len(base) + 1:].replace(os.sep, "/")
        return None


def _same_stamp(source: Path, target: Path) -> bool:
    """copy2 keeps the time: the same size and, to two seconds, the same time is the same file."""
    first, second = _stamp(source), _stamp(target)
    return first is not None and second is not None and first[0] == second[0] and \
        abs(first[1] - second[1]) <= 2_000_000_000


@dataclass
class GoldenOutcome:
    copied: int = 0
    written: int = 0  # gamelist.xml files
    deleted: int = 0
    errors: list = field(default_factory=list)
    kept: int = 0  # media of another collection copied into the game repository (Merkliste 66)
    not_found: int = 0  # of those, gone in the other collection: they stay as they were

    def message(self, plan: GoldenPlan) -> str:
        from translations import tr

        text = tr("golden.done", copied=self.copied, written=self.written, deleted=self.deleted,
                  golden=str(plan.golden))
        if self.kept or self.not_found:
            text += "\n\n" + tr("golden.kept_media", kept=self.kept, not_found=self.not_found,
                                 folder=DONOR_MEDIA_FOLDER)
        if self.errors:
            text += "\n\n" + tr("golden.errors", errors="\n".join(self.errors[:20]))
        return text


class TimeLeft:
    """The time left while files are written (Merkliste 63): from the bytes written so far and the time
    they took; a file counts as FILE_COST bytes more, for making it takes a card or a network drive that long
    (Merkliste 190: after hundreds of tiny files of a port the big ones seemed to need hours). Nothing in the
    first 20 seconds, when the guess would still jump."""

    FILE_COST = 1024 * 1024

    def __init__(self, total: int, clock=None, files: int = 0):
        import time

        self.clock = clock or time.monotonic
        self.total, self.done, self.start = max(total, 0) + files * self.FILE_COST, 0, self.clock()

    def add(self, size: int, files: int = 0) -> None:
        self.done += max(size, 0) + files * self.FILE_COST

    def seconds(self) -> float | None:
        elapsed = self.clock() - self.start
        if elapsed < 20 or self.done <= 0 or self.total <= self.done:
            return None
        return elapsed * (self.total - self.done) / self.done

    def span(self) -> str:
        """"2 h 10 min" or "under 1 min", or nothing yet."""
        from translations import tr

        seconds = self.seconds()
        if seconds is None:
            return ""
        if seconds < 60:
            return tr("time.below_minute")
        if seconds < 3600:
            return tr("time.minutes", minutes=max(1, round(seconds / 60)))
        hours, minutes = divmod(round(seconds / 60), 60)
        return tr("time.hours", hours=hours, minutes=minutes)

    def text(self) -> str:
        """", noch etwa 2 h 10 min" for the end of a progress line, or nothing yet."""
        from translations import tr

        seconds = self.seconds()
        if seconds is None:
            return ""
        if seconds < 60:
            return tr("time.under_minute")  # not "about less than a minute" (Merkliste 100)
        return tr("time.left", span=self.span())


class Stages:
    """One bar over a work of several passes that each count from the beginning: it only moves forward, and the
    line names the step (Merkliste 191). weights: the share of the time each pass usually takes."""

    def __init__(self, report, weights):
        self.report, self.weights, self.reached = report, list(weights), 0

    def step(self, number: int):
        """report(text, done, total) for the pass number (from 1); None if nobody wants the progress."""
        from translations import tr

        if self.report is None:
            return None
        whole, before = sum(self.weights), sum(self.weights[:number - 1])

        def report(text: str, done: int, total: int) -> None:
            share = min(1, done / max(total, 1))
            self.reached = max(self.reached, round(1000 * (before + self.weights[number - 1] * share) / whole))
            self.report(tr("progress.step", step=number, steps=len(self.weights), text=text), self.reached, 1000)

        return report


def golden_progress(report) -> dict:
    """golden_plan's arguments that show its passes as one bar: scanning, filling from other collections,
    planning, comparing. The first two have nothing to do where everything is current."""
    from translations import tr
    from workbench_state import scan_share

    stages = Stages(report, (15, 10, 70, 5))
    scan, fill, planning, compare = (stages.step(number) for number in (1, 2, 3, 4))

    def platforms(step):
        return lambda platform, number, count: step(
            tr("golden.planning", platform=platform, number=number, count=count), number, count)

    return {"scanning": lambda platform, number, count, done, total: scan(
                tr("overview.scanning", platform=platform, done=done, total=total, number=number, count=count),
                *scan_share(number, count, done, total)),
            "filling": platforms(fill), "progress": platforms(planning),
            "comparing": lambda done, total: compare(tr("golden.comparing", done=done, total=total), done, total)}


def run_golden(plan: GoldenPlan, progress=None) -> GoldenOutcome:
    """Brings the golden copy up to date: real copies, an older file of ours is deleted before it is
    replaced; deletes only files of ours. A file that fails is named and the others go on.
    progress(text, done, total) counts the files."""
    from translations import tr
    from workbench_db import Collection

    outcome = GoldenOutcome()
    if plan.problem is not None:
        return outcome
    total, done = len(plan.jobs) + len(plan.deletions), 0
    plan.golden.mkdir(parents=True, exist_ok=True)
    with Collection(plan.root) as collection:
        moved = _moved_games(plan, collection)
        for path in plan.deletions:
            done += 1
            if progress:
                progress(tr("golden.progress", done=done, total=total), done, total)
            target = plan.golden / path
            try:
                if target.is_file():
                    target.unlink()
                collection.drop_golden_file(path)
                outcome.deleted += 1
                _remove_empty_folders(target.parent, plan.golden)
            except OSError as error:
                outcome.errors.append(f"{path}: {error}")
        left = TimeLeft(plan.needed, files=len(plan.jobs))
        for job in plan.jobs:
            done += 1
            if progress:
                progress(tr("golden.progress", done=done, total=total) + left.text(), done, total)
            target = plan.golden / job.path
            try:
                target.parent.mkdir(parents=True, exist_ok=True)
                if target.exists():
                    target.unlink()  # an older copy of ours (or one cut off): replaced, never written into
                if job.text is not None:
                    temporary = target.with_name(target.name + ".tmp")
                    temporary.write_bytes(job.text.encode("utf-8"))
                    os.replace(temporary, target)
                    outcome.written += 1
                    # a .cue whose names changed stays a game's file; only the gamelist.xml has no source
                    source = GAMELIST if job.source is None else _source_key(plan.root, job.source)
                else:
                    copy_whole(job.source, target)
                    outcome.copied += 1
                    source = _source_key(plan.root, job.source)
                size, mtime = _stamp(target)
                left.add(size, files=1)
                collection.set_golden_file(job.path, job.folder, source, size, mtime)
            except OSError as error:
                outcome.errors.append(f"{job.path}: {error}")
        for job in plan.adopted:
            size, mtime = _stamp(plan.golden / job.path) or (None, None)
            collection.set_golden_file(job.path, job.folder, GAMELIST if job.source is None
                                       else _source_key(plan.root, job.source), size, mtime)
        _carry_choices(collection, {old: plan.parts.get(new, new) for old, new in moved.items()} | plan.parts)
        _keep_donor_media(plan, collection, outcome, progress)
        if not outcome.errors:
            built = datetime.now().isoformat(timespec="seconds")
            for folder, key in plan.keys.items():
                collection.save_golden_key(folder, key, built)
            if plan.whole:
                collection.set_stamp(PROGRAM, LAYOUT)
        _save_folder_times(plan.golden, collection)
    return outcome


def _moved_games(plan: GoldenPlan, collection) -> dict[str, str]:
    """path -> new path of the games' files this build puts under another name or into another folder."""
    files, gone = collection.golden_files(), {}
    for path in plan.deletions:
        folder, source = files.get(path, ("", GAMELIST))[:2]
        if source != GAMELIST and f"/{MEDIA_FOLDER}/" not in path:
            gone[folder, source] = path
    moved = {}
    for job in plan.jobs if gone else ():
        if job.source is not None and (job.folder, _source_key(plan.root, job.source)) in gone:
            moved[gone[job.folder, _source_key(plan.root, job.source)]] = job.path
    return moved


def _carry_choices(collection, moved: dict[str, str]) -> None:
    """A lock (x) and what a profile takes or leaves out by hand follow the game to its new place."""
    if not moved:
        return
    for path in collection.locked_games() & moved.keys():
        collection.set_locked(path, False)
        collection.set_locked(moved[path], True)
    with collection._db:
        for name, rules in collection._db.execute("SELECT name, rules_json FROM profiles").fetchall():
            values = json.loads(rules or "{}")
            by_hand = values.get("by_hand") or {}
            if by_hand.keys() & moved.keys():
                values["by_hand"] = {moved.get(path, path): take for path, take in by_hand.items()}
                collection._db.execute("UPDATE profiles SET rules_json = ? WHERE name = ?", (json.dumps(values), name))


def kept_path(repository_folder: Path, path: str) -> Path:
    """Where a donor's medium is kept in the game repository: its whole path below the drive, so that two
    donors never meet ("Donor Media/Games/Sets/Backup/Golden Copy/nes/Media/x.png")."""
    source = Path(path)
    return Path(repository_folder) / DONOR_MEDIA_FOLDER / source.relative_to(source.anchor)


KEEP_BLOCK = 500  # kept media written to the database at a time; a stop repeats at most one block


def _keep_donor_media(plan: GoldenPlan, collection, outcome: GoldenOutcome, progress=None) -> None:
    """After the golden copy: every medium enriching took from another collection is copied into the game
    repository, so that the other collection may go (Merkliste 66). The golden copy keeps its files; the
    database names the copy from now on. One gone in the other collection stays as it was."""
    from translations import tr

    total = len(plan.to_keep)
    left = TimeLeft(total)
    pending = 0
    for done, path in enumerate(plan.to_keep, 1):
        if pending >= KEEP_BLOCK:
            collection._db.commit()  # in blocks: the database often lies on the network drive (Merkliste 71)
            pending = 0
        if progress:
            progress(tr("golden.keeping", done=done, total=total) + left.text(), done, total)
        left.add(1)
        source, kept = Path(path), kept_path(collection.repository.folder, path)
        try:
            if not source.is_file():
                outcome.not_found += 1
                continue
            if _stamp(kept) != _stamp(source):
                kept.parent.mkdir(parents=True, exist_ok=True)
                copy_whole(source, kept)
        except OSError as error:
            outcome.errors.append(f"{path}: {error}")
            continue
        collection.keep_donor_medium(path, str(kept.absolute()), _source_key(plan.root, source),
                                     _source_key(plan.root, kept.absolute()))
        pending += 1
        outcome.kept += 1
    collection._db.commit()


def _remove_empty_folders(folder: Path, golden: Path) -> None:
    if folder.is_relative_to(golden):
        drop_part(folder)
    while folder != golden and folder.is_relative_to(golden):
        try:
            folder.rmdir()  # only an empty one
        except OSError:
            return
        folder = folder.parent


def golden_states(root: Path, config, rows) -> dict[str, str]:
    """platform folder -> missing, current or outdated, for the scanned platforms of the overview."""
    from workbench_db import Collection, golden_state

    with Collection(root) as collection:
        states = {row.folder: golden_state(collection, row, config) for row in rows}
    return {folder: state for folder, state in states.items() if state is not None}


# The view of the golden copy (g in the overview) --------------------------------------------------------

@dataclass
class GoldenGame:
    """A game file of a platform's golden copy, a row of its page: what its gamelist.xml says about it."""

    folder: str  # its folder in the golden copy (nes)
    file: str  # its path in that folder (Contra (USA).nes)
    source_folder: str  # the folder of the collection it came from
    source: str  # its path there (nes/057 Contra (USA).nes)
    size: int = 0
    info: dict = field(default_factory=dict)  # name, description, rating, ... as workbench_gamelist.FIELDS
    media: dict = field(default_factory=dict)  # category -> [paths in its gamelist entry]
    reason: str | None = None  # why the chosen profile leaves it out
    locked: bool = False  # locked by hand: no export takes it (Merkliste 29)
    edited: set = field(default_factory=set)  # its fields changed by hand (e), marked ✎ (Merkliste 32)
    rom: str | None = None  # its name in the source folder, where source is a whole path (included collection)
    choice: object = None  # workbench_profiles.Choice: what the chosen profile decides about it, x and k change it
    on_device: str | None = None  # the page of a device: "new" or "changed" at its next export
    leaving: bool = False  # discarded in the collection by hand since: the next F12 replaces or removes it
    scraped: str | None = None  # when something of it came from ScreenScraper ("": not known), None: nothing did
    boxes: set = field(default_factory=set)  # media named <image> that were box art in the collection
    origins: dict = field(default_factory=dict)  # path of a medium in its entry -> the collection it comes from
    verified: bool | None = None  # whether No-Intro's lists hold its file; None: no list for its platform (P1)

    @property
    def source_rom(self) -> str:
        """Its file's name in the folder of the collection it came from, as the database keeps its information
        there ("057 Contra (USA).nes", "Featured Games/x.sfc" stays "x.sfc" in sfc/Featured Games)."""
        if self.rom is not None:
            return self.rom
        prefix = f"{self.source_folder}/"
        return self.source[len(prefix):] if self.source.startswith(prefix) else PurePosixPath(self.source).name

    @property
    def path(self) -> str:
        """Its path in the golden copy, as the database keeps it: "nes/Contra (USA).nes"."""
        return f"{self.folder}/{self.file}"

    @property
    def name(self) -> str:
        """The name its gamelist entry gives it, else its file with the folder it lies in (two discs of the
        same name in different subfolders stay apart)."""
        return (self.info.get("name") or "").strip() or self.file

    @property
    def media_count(self) -> int:
        return sum(len(paths) for paths in self.media.values())

    @property
    def described(self) -> bool:
        return bool((self.info.get("description") or "").strip())

    def facts(self, ascii: bool = False) -> dict[str, str]:
        """Rating as stars, players and year as the list of a platform shows them."""
        from workbench_view import players_text, stars

        year = str(self.info.get("release_date") or "")[:4]
        return {"rating": stars(self.info.get("rating"), ascii),
                "players": players_text(self.info.get("players")),
                "year": year if len(year) == 4 and year.isdigit() else ""}

    def sort_key(self, column: str) -> tuple:
        """The key for a click on a column's heading; games without a value come last (in both directions the
        caller turns round only those with one)."""
        import re

        if column == "name":
            return (0, self.name.casefold())
        if column == "media":
            return (0, self.media_count)
        if column == "desc":
            return (0, int(self.described))
        if column == "size":
            return (0, self.size)
        if column == "rating":
            rating = self.info.get("rating")
            return (0, rating) if isinstance(rating, (int, float)) and rating > 0 else (1, 0)
        if column == "players":
            numbers = [int(number) for number in re.findall(r"\d+", str(self.info.get("players") or ""))]
            return (0, max(numbers)) if numbers else (1, 0)
        if column == "on_device":
            from workbench_devices import game_text

            return (0, game_text(self).casefold())
        if column == "year":
            year = self.facts()["year"]
            return (0, int(year)) if year else (1, 0)
        raise ValueError(column)


GAME_COLUMNS = ("name", "media", "desc", "size", "rating", "players", "year")  # the page's columns, in order


def sort_games(games: list, column: str, descending: bool = False) -> list:
    """The games by a column (then by name); those without a value stay last in both directions."""
    by_name = sorted(games, key=lambda game: (game.name.casefold(), game.file.casefold()))
    if column == "name":
        return list(reversed(by_name)) if descending else by_name
    known = [game for game in by_name if game.sort_key(column)[0] == 0]
    unknown = [game for game in by_name if game.sort_key(column)[0] != 0]
    return sorted(known, key=lambda game: game.sort_key(column)[1], reverse=descending) + unknown


@dataclass
class GoldenPage:
    """What the golden copy holds for a platform of the overview: a few fields per folder, its games."""

    title: str
    subtitle: str
    blocks: list  # the fields of each folder (workbench_view blocks), or the note that it holds nothing
    folder: Path | None  # its (first) folder in the golden copy, for o; None if there is none
    games: list = field(default_factory=list)  # GoldenGame, by name
    selection: object = None  # of the chosen profile; None: the whole golden copy
    platform: str | None = None  # the folder of the collection
    device: bool = False  # the games of a device: every folder, with what its profile does (workbench_devices)
    name: str = ""  # platform as it is shown: one that only an included collection has by its folder here


def _read_entries(gamelist: Path) -> dict | None:
    """The entries of a gamelist.xml of the golden copy: rom path -> (info, media); None without one."""
    import xml.etree.ElementTree as ET

    from workbench_gamelist import FIELDS, MEDIA_TAGS, _value, scale_ratings

    try:
        tree = ET.parse(gamelist)
    except (OSError, ET.ParseError):
        return None
    entries = {}
    for game in tree.getroot().iter("game"):
        rom = (game.findtext("path") or "").strip().removeprefix("./")
        info, media = {}, {}
        for child in game:
            text = (child.text or "").strip()
            if child.tag == "scrap" and child.attrib:  # who fetched it and when; it has no text (Merkliste 279)
                info.setdefault("extra", []).append(["scrap", text, dict(child.attrib)])
                continue
            if not text:
                continue
            if child.tag in FIELDS:
                value = _value(child.tag, text)
                if value is not None:
                    info[FIELDS[child.tag]] = value
            elif child.tag == "genreid":
                info.setdefault("extra", []).append(["genreid", text, {}])
            elif child.tag in MEDIA_TAGS or text.startswith(f"./{MEDIA_FOLDER}/"):
                media.setdefault(child.tag, []).append(text)
        entries[rom] = (info, media)
    scale_ratings([info for info, _media in entries.values()])
    return entries


def golden_page(root: Path, platform: str | None, state: str | None = None, selection=None) -> GoldenPage:
    """What the golden copy holds for a platform of the overview (with the folders that go into it): per folder
    where it is, its game files, size, media and gamelist.xml; and every game file with what its gamelist.xml
    says. With a profile's selection (workbench_profiles.select), the files it leaves out carry the reason.
    platform None: every folder (the page of a device). Reads the database's list of the golden copy's files and
    its gamelist.xml; changes nothing."""
    from translations import tr
    from workbench_db import Collection, media_origin, scraped_on, split_key
    from workbench_dat import GOOD, RENAMED, golden_results
    from workbench_gamelist import is_box_art

    root = Path(root)
    golden = golden_folder(root)
    with Collection(root) as collection:
        members = set(collection.members(platform)) if platform is not None else set()
        members |= {key for key, target in collection.merges().items() if target in members}  # its subfolders
        files = {path: values for path, values in collection.golden_files().items()
                 if platform is None or values[0] in members}
        locked = collection.locked_games()
        known = {folder: collection.game_info(folder) for folder in {values[0] for values in files.values()}}
        edited = {folder: {rom: info["edited"] for rom, info in games.items() if info["edited"]}
                  for folder, games in known.items()}
        scraper_days = collection.scraper_days()
        discarded = {folder: {rom for rom, (_size, _mtime, decision) in collection.moves(folder).items()
                              if decision == "delete"} for folder in edited}
        checked = golden_results(collection, files)
    names = sorted({path.split("/", 1)[0] for path in files}, key=str.casefold)
    source, name = split_key(platform) if platform is not None else (None, "")  # "+Backup|SFC": never shown so
    shown = names[0] if source is not None and names else name
    title = tr("golden.view.title", platform=shown)
    if golden is None or not names:
        return GoldenPage(title, "", [("note", tr("golden.view.none", platform=shown))], None, name=shown)
    source_roms = SourceRoms(root)
    blocks: list = []
    games: list = []
    decided = {}  # (golden folder, file) -> what the profile decides about its game
    for choice in (selection.choices if selection is not None else []):
        for relative in (choice.rom, *choice.files):
            decided.setdefault((choice.folder, relative), choice)
    for name in names:
        folder = golden / name
        own = {path: values for path, values in files.items() if path.split("/", 1)[0] == name}
        # a gamelist.xml the golden copy writes, or one copied as it is (Daphne's own, Merkliste 90/97)
        lists = {path for path, values in own.items()
                 if values[1] == GAMELIST or path.split("/", 1)[1].casefold() == "gamelist.xml"}
        found = {path: values for path, values in own.items()
                 if not path.startswith(f"{name}/{MEDIA_FOLDER}/") and path not in lists}
        media = [path for path in own if path.startswith(f"{name}/{MEDIA_FOLDER}/")]
        has_gamelist = bool(lists)
        entries = _read_entries(folder / "gamelist.xml") if has_gamelist else None
        named = None if entries is None else {rom.casefold() for rom in entries}
        games_here = {f"{name}/{path}" for path in _games_among([path.split("/", 1)[1] for path in found],
                                                                  has_gamelist, named)}
        # a game that is a folder (ace.daphne/...) is one row: its files together (Merkliste 97)
        for path in sorted(games_here - found.keys(), key=str.casefold):
            inside = {key: values for key, values in found.items() if key.startswith(f"{path}/")}
            key, (source_folder, source, _size, _mtime) = min(inside.items()) if inside else (path, (None, "", 0, None))
            tail = key[len(path):]  # "/ace.dat": the source's folder is its path without it
            # an included collection keeps it as a Windows path: O:\...\daphne\ace.daphne\ace.dat
            source = source[:-len(tail)] if tail and source.replace("\\", "/").endswith(tail) else source
            found[path] = (source_folder, source, sum(values[2] or 0 for values in inside.values()), None)
        within = {path for path in found if any(path.startswith(f"{game}/") for game in games_here)}
        others = {path for path in found if path not in games_here and path not in within}
        found = {path: values for path, values in found.items() if path in games_here}
        size = sum(values[2] or 0 for values in own.values())
        blocks.append(("heading", tr("golden.view.platform", folder=name)))
        blocks.append(("field", tr("golden.view.folder"), str(folder)))
        blocks.append(("field", tr("golden.view.games"), str(len(found))))
        blocks.append(("field", tr("golden.view.size"), megabytes(size)))
        if others:  # save games, settings, BIOS: copied with the games, but none of them
            blocks.append(("field", tr("golden.view.other_files"), str(len(others))))
        blocks.append(("field", tr("golden.view.media"), str(len(media))))
        blocks.append(("field", "gamelist.xml", tr("golden.view.entries", count=len(entries))
                       if entries is not None else tr("golden.view.gamelist_missing")))
        if state:
            blocks.append(("field", tr("golden.view.state"), tr(f"overview.golden.{state}")))
        for path, (source_folder, source, file_size, _mtime) in found.items():
            relative = path.split("/", 1)[1]
            info, game_media = (entries or {}).get(relative, ({}, {}))
            choice = decided.get((name, relative))
            game = GoldenGame(name, relative, source_folder, source, file_size or 0, info, game_media,
                              choice.reason if choice is not None else None, path in locked)
            game.choice = choice
            game.rom = source_roms.rom(source_folder, source)
            game.edited = set(edited.get(source_folder, {}).get(game.source_rom, set()))
            game.leaving = game.source_rom in discarded.get(source_folder, ())
            if name in checked.listed:
                verdict = checked.results.get(path)
                game.verified = verdict is not None and verdict.result in (GOOD, RENAMED)
            sources = {medium: files.get(f"{name}/{medium.removeprefix('./')}", (None, None))[1]
                       for paths in game_media.values() for medium in paths}
            game.origins = {medium: media_origin(source, root) for medium, source in sources.items()}
            game.boxes = {medium for medium, source in sources.items() if source is not None and is_box_art(source)}
            game.scraped = max((day for day in (scraped_on(sources.values(), scraper_days),
                                                known.get(source_folder, {}).get(game.source_rom, {}).get("scraped"))
                                if day is not None), default=None)
            games.append(game)
    subtitle = str(golden / names[0]) if len(names) == 1 else str(golden)
    return GoldenPage(title, subtitle, blocks, golden / names[0], sort_games(games, "name"), selection, platform,
                      name=shown)


def lock_game(root: Path, game: GoldenGame, locked: bool) -> bool:
    """x or k on a game of the golden copy's page (Merkliste 29): locks it (no export takes it, a copy an earlier
    export made goes at the next one) or frees it again. Stored in the database; the golden copy stays as it is.
    Returns whether anything changed."""
    from workbench_db import Collection

    if game.locked == locked:
        return False
    with Collection(root) as collection:
        collection.set_locked(game.path, locked)
    game.locked = locked
    if locked and game.reason is not None:
        game.reason = "locked"
    elif not locked and game.reason == "locked":
        game.reason = None  # what the profile says about it shows when the page is opened again
    return True


def take_game(root: Path, page: GoldenPage, game: GoldenGame, take: bool) -> tuple[bool, str]:
    """x (take False) and k (True) on a game of the golden copy's page: without a profile the lock for every export
    (Merkliste 29), with one the game is left out of it or brought into it, whatever its rules say (153).
    Returns whether anything changed, and the line for the status."""
    from translations import tr
    from workbench_profiles import choose_by_hand

    if page.selection is None:
        if take and not game.locked:
            return False, tr("golden.not_locked", name=game.name)
        return lock_game(root, game, not take), tr("golden.unlocked" if take else "golden.locked", name=game.name)
    profile, choice = page.selection.profile.name, game.choice
    if game.locked:
        return False, tr("profile.hand_locked", name=game.name)
    if choice is None:
        return False, tr("profile.hand_none", name=game.name)
    if take == (choice.reason is None):
        return False, tr("profile.hand_same_in" if take else "profile.hand_same_out", name=game.name, profile=profile)
    choose_by_hand(root, page.selection, [choice], take)
    for other in page.games:
        if other.choice is choice:
            other.reason = choice.reason
    return True, tr("profile.hand_in" if take else "profile.hand_out", name=game.name, profile=profile)


def exclude_game(root: Path, game: GoldenGame, exclude: bool) -> tuple[bool, str]:
    """The button, x and k in the view of a game of the golden copy (Merkliste 168): no export takes the game, or
    all may again; also with a profile chosen, whose own choice x and k on the list make.
    Returns whether anything changed, and the line for the status."""
    from translations import tr

    if not exclude and not game.locked:
        return False, tr("golden.not_locked", name=game.name)
    return lock_game(root, game, exclude), tr("golden.locked" if exclude else "golden.unlocked", name=game.name)




FILE_NAME_STAMP = "filename|"  # + folder|rom of the collection: the file name planned by hand (Merkliste 94)


def planned_file_names(root: Path, folder: str) -> dict[str, str]:
    """The file names planned by hand for files of a folder of the collection: rom -> new name."""
    from workbench_db import Collection

    prefix = f"{FILE_NAME_STAMP}{folder}|"
    with Collection(root) as collection:
        rows = collection._db.execute("SELECT name, stamp FROM stamps WHERE name LIKE 'filename|%'").fetchall()
    return {name[len(prefix):]: stamp for name, stamp in rows if name.startswith(prefix)}


def plan_file_name(root: Path, game: GoldenGame, new: str) -> str | None:
    """F2 on a game of the golden copy (Merkliste 94): the name its file gets there, without or with its
    extension ("Captain Saver" for 210 Captain Saver.nes). Only planned, in the database; the next F12 renames
    it in the golden copy, the collection stays as it is. An empty name takes it back. Returns a problem, or
    None. A name another file of the folder has already is refused."""
    from translations import tr
    from workbench_db import Collection

    suffix = PurePosixPath(game.file).suffix
    stem = safe_file_name(new.strip())
    if stem.casefold().endswith(suffix.casefold()) and suffix:
        stem = stem[: -len(suffix)].rstrip(". ")
    key = f"{FILE_NAME_STAMP}{game.source_folder}|{game.source_rom}"
    with Collection(root) as collection:
        if not stem:
            with collection._db:
                collection._db.execute("DELETE FROM stamps WHERE name = ?", (key,))
            return None
        name = str(PurePosixPath(game.file).with_name(stem + suffix))
        if name.casefold() != game.file.casefold():
            taken = {path.casefold() for path in collection.golden_files()}
            planned = {stamp.casefold() for other, stamp in collection._db.execute(
                "SELECT name, stamp FROM stamps WHERE name LIKE 'filename|%'") if other != key}
            if f"{game.folder}/{name}".casefold() in taken or name.casefold() in planned:
                return tr("filename.taken", name=name)
        collection.set_stamp(key, name)
    return None


def golden_game_info(root: Path, game: GoldenGame) -> dict | None:
    """What the database knows about a game of the golden copy: the information of its file in the folder of the
    collection it came from (the form of e shows it, Merkliste 32); None if nothing."""
    from workbench_db import Collection

    with Collection(root) as collection:
        return collection.game_info(game.source_folder).get(game.source_rom)


def edit_golden_game(root: Path, game: GoldenGame, form: dict) -> list[str]:
    """e on a game of the golden copy (Merkliste 32): the form is saved in the database, for the file in the
    folder of the collection it came from, as e there does (the collection itself stays as it is; a field
    changed by hand stays against later imports). Its gamelist.xml in the golden copy gets it at the next F12;
    the page shows it at once. ValueError if a value is wrong. Returns the changed columns."""
    from workbench_db import Collection
    from workbench_view import parse_form

    values = parse_form(form)
    with Collection(root) as collection:
        changed = collection.save_edits(game.source_folder, game.source_rom, values)
    for column in changed:
        if column == "genreid":
            others = [item for item in game.info.get("extra") or [] if item[0] != "genreid"]
            game.info["extra"] = others + ([["genreid", str(values[column]), {}]] if values.get(column) else [])
        elif column in values:
            if values[column] in (None, ""):
                game.info.pop(column, None)
            else:
                game.info[column] = values[column]
    game.edited |= set(changed)
    return changed


def take_gift(game: GoldenGame, gift) -> None:
    """What the user just picked at ScreenScraper, on the page at once; its gamelist.xml gets it at the next F12."""
    from datetime import datetime

    game.info.update(gift.values)
    for category, path in gift.media.items():
        game.media.setdefault(category, []).append(Path(path).as_posix())
    game.scraped = datetime.now().isoformat(timespec="seconds")


def golden_game_blocks(game: GoldenGame, golden: Path | None = None, wanted=(), versions=None) -> tuple[str, str, list]:
    """(title, file, blocks) of the view of a game of the golden copy (Enter on its row)."""
    from workbench_gameview import golden_game_view

    view = golden_game_view(game, golden, wanted, versions)
    return view.title, view.file, view.blocks


def open_in_file_manager(folder: Path) -> str | None:
    """Opens the folder in Explorer (Windows) or the file manager (elsewhere); returns an error, if any."""
    import subprocess
    import sys

    from translations import tr

    if sys.platform not in ("win32", "darwin") and not (
            shutil.which("xdg-open") and (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))):
        return tr("golden.view.no_file_manager")  # over SSH or on the console (Merkliste 222)
    try:
        if sys.platform == "win32":
            os.startfile(str(folder))  # noqa: S606 - the user's own folder
        else:
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(folder)])
    except OSError as error:
        return str(error)
    return None


@dataclass
class GoldenRow:
    """One folder of the golden copy, for its overview (g): where it came from and what it holds."""

    name: str  # the folder in the golden copy (snes, megadrive)
    platform: str  # the platform of the overview it belongs to (the folder the others go into)
    sources: list  # the folders of the collection its files came from
    games: int = 0
    size: int = 0
    media: int = 0
    gamelist: bool = False
    state: str | None = None  # missing, current or outdated as the overview's column; scraped: a scraper added
    points: int | None = None  # the metadata points of its games, from its gamelist.xml (None: none read)
    found: list = field(default_factory=list)  # (name, file, size, workbench_filter.Facts) of each game, for the search

    @property
    def folder(self) -> str:  # as the overview's rows: workbench_platforms.group_rows groups by it
        return self.name

    @property
    def complete(self) -> int | None:
        """Metadata complete, weighted as in the overview of the collection (workbench_db.METADATA_WEIGHTS)."""
        from workbench_db import METADATA_TOTAL, percent

        return percent(self.points, self.games * METADATA_TOTAL if self.points is not None else None)


def complete_of(rows) -> int | None:
    """Metadata complete of several folders together (a manufacturer, the total line)."""
    from workbench_db import METADATA_TOTAL, percent

    counted = [row for row in rows if row.points is not None and row.games]
    return percent(sum(row.points for row in counted), sum(row.games for row in counted) * METADATA_TOTAL)


# gamelist.xml -> (its size and time, rom -> points, rom -> (name, facts for the filters)), so that g reads each one once
_POINTS: dict = {}


def _filter_facts(info: dict, media):
    """What the filters of the golden copy's page look at in one entry of a gamelist.xml."""
    from workbench_db import has_metadata
    from workbench_filter import NO_DESCRIPTION, NO_PICTURE, Facts
    from workbench_profiles import genre_number

    rating, year = info.get("rating"), str(info.get("release_date") or "")[:4]
    missing = [state for state, field_name in ((NO_PICTURE, "image"), (NO_DESCRIPTION, "description"))
               if not has_metadata(field_name, info, media)]
    return Facts(genre_number(info), rating if isinstance(rating, (int, float)) and rating > 0 else None,
                 int(year) if len(year) == 4 and year.isdigit() else None, tuple(missing))


def _points_by_rom(gamelist: Path) -> dict | None:
    """rom -> the metadata points of its entry in a gamelist.xml of the golden copy; None without one."""
    from workbench_db import metadata_score

    try:
        stat = gamelist.stat()
    except OSError:
        return None
    stamp = (stat.st_size, stat.st_mtime_ns)
    known = _POINTS.get(str(gamelist))
    if known is not None and known[0] == stamp:
        return known[1]
    entries = _read_entries(gamelist)
    points = None if entries is None else {
        rom.casefold(): metadata_score(info, media.keys()) for rom, (info, media) in entries.items()}
    _POINTS[str(gamelist)] = (stamp, points, {
        rom.casefold(): (info.get("name"), _filter_facts(info, media.keys()))
        for rom, (info, media) in (entries or {}).items()})
    return points


def _games_among(files, has_gamelist: bool, named) -> list:
    """Which of a golden folder's files (its paths in the folder; no media, no gamelist.xml) are games
    (Merkliste 23): the ones its gamelist.xml names, one per game. Track files of a game, data and settings of
    an emulator, save games and BIOS files are copied with them, but are no games; a folder without a
    gamelist.xml (themes, ports, tools) holds none. named: the gamelist.xml's entries, casefolded; None when
    it cannot be read (then every file but save games, settings and BIOS files counts, as before)."""
    from workbench_gamelist import is_bios, is_side_file

    if not has_gamelist:
        return []
    found = [path for path in files if not is_side_file(path) and not is_bios(PurePosixPath(path).name)]
    if named is None:
        return found
    games = [path for path in found if path.casefold() in named]
    # a game that is a folder (Daphne: ace.daphne/ace.dat, Merkliste 90) counts once, by its folder
    folders = {path.split("/", 1)[0] for path in found if "/" in path and path.split("/", 1)[0].casefold() in named}
    return games + sorted(folders, key=str.casefold)


def folder_matches(row: GoldenRow, pattern: str) -> bool:
    """The filter of the golden copy's page (Merkliste 143): the folder, its manufacturer and the folders of the
    collection it came from."""
    from rom_cleanup_workbench import text_matches
    from workbench_db import shown_key
    from workbench_platforms import manufacturer_label

    return text_matches([row.name, manufacturer_label(row.name) or "", *map(shown_key, row.sources)], pattern)


def golden_overview(root: Path, states: dict | None = None) -> list[GoldenRow]:
    """Every folder of the golden copy, by name, from the database's list of its files and one look at each
    gamelist.xml and at each folder's time (a scraper may have added something: state "scraped"). states: platform folder -> state of its
    golden copy (the overview's column)."""
    from workbench_db import Collection
    from workbench_filter import LOCKED, NO_DESCRIPTION, NO_PICTURE, Facts

    with Collection(root) as collection:
        files = collection.golden_files()
        targets = collection.merges()
        locked = collection.locked_games()
    rows: dict[str, GoldenRow] = {}
    candidates: dict[str, dict] = {}  # golden folder -> its files but media and gamelist.xml, with their size
    for path, (folder, source, size, _mtime) in files.items():
        name, _, rest = path.partition("/")
        head = targets.get(folder) or folder
        head = targets.get(head) or head
        row = rows.setdefault(name.casefold(), GoldenRow(name, head, []))
        if folder not in row.sources:
            row.sources.append(folder)
        row.size += size or 0
        if rest.startswith(f"{MEDIA_FOLDER}/"):
            row.media += 1
        elif source == GAMELIST or rest.casefold() == "gamelist.xml":  # Daphne's own, copied as it is (90)
            row.gamelist = True
        else:
            candidates.setdefault(name.casefold(), {})[rest] = size or 0
    scraped = {name.casefold() for name in [*scraped_folders(root), *(found[0] for found in new_media(root, True))]}
    golden = golden_folder(root)
    for key, row in rows.items():
        points = _points_by_rom(golden / row.name / "gamelist.xml") if golden is not None and row.gamelist             else None
        sizes = candidates.get(key, {})
        games = _games_among(sizes, row.gamelist, points)
        row.games = len(games)
        known = _POINTS[str(golden / row.name / "gamelist.xml")][2] if points is not None else {}
        for rom in games:  # a game that is a folder (Daphne): its files together
            size = sizes[rom] if rom in sizes else sum(
                size for file, size in sizes.items() if file.startswith(f"{rom}/"))
            name, facts = known.get(rom.casefold()) or (None, Facts(states=(NO_PICTURE, NO_DESCRIPTION)))
            if f"{row.name}/{rom}" in locked:
                facts = replace(facts, states=(*facts.states, LOCKED))
            row.found.append((name or PurePosixPath(rom).stem, rom, size, facts))
        if points is not None:
            row.points = sum(points[rom.casefold()] for rom in games)
    for row in rows.values():
        row.sources.sort(key=str.casefold)
        row.state = "scraped" if row.name.casefold() in scraped else (states or {}).get(row.platform)
    return sorted(rows.values(), key=lambda row: row.name.casefold())
