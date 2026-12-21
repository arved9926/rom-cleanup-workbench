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

"""Mixed folders (Merkliste 68): a folder with games of several platforms (Retropie32: shmups, collections) is
spread over the platforms of the golden copy. j on it asks first, with what can go where and what stays out.
After yes, the folder is left out itself and stands in the overview as one folder per platform ("shmups
[pcengine]"), each with only the files of its platform; those go into their platform like any folder that
goes into another one, and the rules decide about doubles there. A platform the golden copy has no folder for
gets one of its own. What stays out is listed in a file in the game repository, for copying by hand.

How a file finds its platform: its extension (workbench_extension_table), in a ZIP the extension of the game
file inside, if all of them point to one platform. A subfolder named after a platform or an emulator (neogeo,
fba, mame2003) gives its ZIPs and its files of that platform to that platform. Everything else stays out:
.bin, CD images, extensions of several systems, arcade sets (a ZIP of chip files says nothing of its system).
"""

from __future__ import annotations

import os
import re
import sys
import zipfile
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

from workbench_extension_table import EXTENSION_PLATFORM

# "shmups [pcengine]": the key of the files of a mixed folder for one platform
_KEY_RE = re.compile(r"^(?P<folder>.+) \[(?P<platform>[0-9a-z][0-9a-z_+-]*)\]$")
ARCHIVES = {".zip", ".7z"}
CD_IMAGES = {".chd", ".cue", ".iso", ".img", ".ccd", ".mds", ".mdf", ".toc", ".cbn", ".nrg", ".pbp"}
# Not games: what a frontend, scraper or emulator keeps beside them. These are no part of any count.
NO_GAME = {
    ".xml", ".txt", ".nfo", ".pdf", ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".mp4", ".mkv", ".avi",
    ".mp3", ".ogg", ".wav", ".cfg", ".ini", ".json", ".dat", ".db", ".md5", ".sfv", ".sha1", ".crc", ".diz",
    ".url", ".lnk", ".htm", ".html", ".log", ".bak", ".ips", ".bps", ".ups", ".xdelta", ".m3u", ".sh",
    ".hi", ".nv", ".fs", ".state", ".srm", ".sav", ".eep", ".rtc", ".brm", ".mcr", ".inp", ".cht", ".opt",
}
# Subfolders of a frontend or emulator beside the games: never games.
_SIDE_FOLDERS = {"downloaded_images", "downloaded_media", "media", "images", "videos", "manuals", "snap", "snaps",
                 "wheel", "boxart", "marquee", "marquees", "screenshots", "titles", "covers", "imgs", "art",
                 "artwork", "hi", "hiscore", "nvram", "cfg", "saves", "savestates", "states", "memcard"}
# Subfolders named after an emulator: their ZIPs are its sets (Grundregel).
_EMULATOR_PLATFORM = {"fba": "fbneo", "fbneo": "fbneo", "fbalpha": "fbneo", "finalburn": "fbneo",
                      "finalburnneo": "fbneo", "mame": "mame", "mame2000": "mame", "mame2003": "mame",
                      "mame2003-plus": "mame", "mame2010": "mame", "mame2015": "mame", "mame2016": "mame",
                      "advmame": "mame", "mame4all": "mame", "neogeo": "neogeo", "cps1": "cps1", "cps2": "cps2",
                      "cps3": "cps3"}

# Why a file stays out; the keys of distribute.reason.* in translations
BIN, CD, AMBIGUOUS, ARCADE, MIXED, UNKNOWN, ARCHIVE = ("bin", "cd", "ambiguous", "arcade", "mixed", "unknown",
                                                       "archive")


class DistributedFolder(type(Path())):
    """The files of a mixed folder that belong to one platform: the path is the real folder's, platform says
    which of its files count. Paths built from it (folder / name) are ordinary paths of the real files."""

    platform = None

    def __init__(self, *args, platform: str | None = None):
        if sys.version_info >= (3, 12):
            super().__init__(*args)
        else:  # __new__ has read the path already (Merkliste 200: the AppImage has Python 3.10)
            super().__init__()
        self.platform = platform

    if sys.version_info < (3, 12):  # what with_segments does from 3.12 on
        @classmethod
        def _from_parsed_parts(cls, *parsed):
            return type(Path())._from_parsed_parts(*parsed)

    def with_segments(self, *segments):
        return Path(*segments)

    def __repr__(self):
        return f"DistributedFolder({str(self)!r}, platform={self.platform!r})"


def split_distributed(folder: str) -> tuple[str, str] | None:
    """"shmups [pcengine]" -> ("shmups", "pcengine"); None for any other folder name."""
    found = _KEY_RE.match(folder)
    return (found["folder"], found["platform"]) if found else None


def distributed_key(key: str, platform: str) -> str:
    return f"{key} [{platform}]"


def is_distributed_key(key: str) -> bool:
    from workbench_db import plain_name

    return split_distributed(plain_name(key)) is not None


def walk_key(directory: Path) -> str:
    """A folder's key for caches of folder listings: a distributed folder is not its real folder."""
    platform = getattr(directory, "platform", None)
    return f"{directory}|{platform}" if platform else str(directory)


@dataclass
class Distribution:
    """What a mixed folder holds: the files of each platform (names relative to the folder, "/" between
    folders) and those that stay out with their reason and, where one is likely, their platform."""

    platforms: dict = field(default_factory=dict)  # platform -> [relative name]
    out: list = field(default_factory=list)  # (relative name, reason, platform or "")

    @property
    def games(self) -> int:
        return sum(len(names) for names in self.platforms.values())

    def reasons(self) -> Counter:
        return Counter(reason for _name, reason, _platform in self.out)


def _members(path: Path) -> list[str] | None:
    try:
        with zipfile.ZipFile(path) as archive:
            return [info.filename for info in archive.infolist() if not info.is_dir()]
    except (zipfile.BadZipFile, OSError, RuntimeError, NotImplementedError, EOFError):
        return None


def _platform_of(name: str) -> tuple[str | None, str | None]:
    """(platform, None) for a game file a platform owns by its extension; (None, reason) for one that stays out;
    (None, None) for no game at all."""
    suffix = PurePosixPath(name).suffix.casefold()
    if not suffix or suffix in NO_GAME:
        return None, None if suffix else UNKNOWN
    if suffix in EXTENSION_PLATFORM:
        return EXTENSION_PLATFORM[suffix], None
    if suffix == ".bin":
        return None, BIN
    if suffix in CD_IMAGES:
        return None, CD
    from workbench_extensions import ES_DE_ANDROID

    if any(suffix in extensions for extensions in ES_DE_ANDROID.values()):
        return None, AMBIGUOUS
    return None, UNKNOWN


def classify(path: Path, relative: str, folder_platform: str | None = None) -> tuple[str | None, str | None]:
    """Where one file goes: (platform, None), (None, reason) or (None, None) for no game. folder_platform: the
    platform a subfolder is named after (neogeo, fba): its ZIPs and its files of that platform go there."""
    suffix = PurePosixPath(relative).suffix.casefold()
    if suffix in ARCHIVES:
        if folder_platform is not None:
            return folder_platform, None
        if suffix == ".7z":
            return None, ARCHIVE  # its content cannot be read here
        members = _members(path)
        if members is None:
            return None, ARCHIVE
        found = [_platform_of(member) for member in members]
        found = [item for item in found if item != (None, None)]  # the game files in it
        games = {platform for platform, _reason in found if platform}
        reasons = {reason for _platform, reason in found if reason}
        if len(games) == 1 and not reasons:
            return games.pop(), None
        if len(found) > 2 and reasons:
            return None, ARCADE  # chip files of an arcade set (4dwarrio.zip: .bin, .rom, .u1 ...)
        if len(games) > 1:
            return None, MIXED
        if not found:
            return None, UNKNOWN
        return None, reasons.pop() if len(reasons) == 1 else AMBIGUOUS
    platform, reason = _platform_of(relative)
    if folder_platform is not None and reason in (BIN, AMBIGUOUS, UNKNOWN):
        return folder_platform, None  # neogeo/xyz.rom: the folder says it
    return platform, reason


def _subfolder_platform(name: str) -> str | None:
    """The platform a subfolder is named after: an emulator (fba, mame2003) or a system (neogeo, snes)."""
    folded = name.casefold()
    if folded in _EMULATOR_PLATFORM:
        return _EMULATOR_PLATFORM[folded]
    from workbench_platforms import BATOCERA, system_of, target_name

    system = system_of(name)
    return (target_name(system, BATOCERA) or system) if system else None


_cache: dict = {}


def distribution(directory: Path) -> Distribution:
    """What the mixed folder holds, platform by platform (see the module's text). Read again only when a
    file changed (the ZIPs are opened for the names of their files)."""
    files = list(_walk(Path(directory)))
    signature = tuple((relative, size, mtime) for relative, _path, size, mtime, _platform in files)
    cached = _cache.get(str(directory))
    if cached is not None and cached[0] == signature:
        return cached[1]
    result = Distribution()
    for relative, path, _size, _mtime, folder_platform in files:
        platform, reason = classify(path, relative, folder_platform)
        if platform:
            result.platforms.setdefault(platform, []).append(relative)
        elif reason:
            guess = EXTENSION_PLATFORM.get(PurePosixPath(relative).suffix.casefold(), "")
            result.out.append((relative, reason, guess))
    _cache[str(directory)] = (signature, result)
    return result


def _walk(directory: Path):
    """(relative name, path, size, change time, platform of the subfolder) of every file below the folder,
    without hidden ones and folders of a frontend or emulator."""
    for current, folders, names in os.walk(directory):
        here = Path(current)
        relative_folder = here.relative_to(directory).as_posix()
        top = relative_folder == "."
        folders[:] = sorted(name for name in folders if not name.startswith(".")
                            and name.casefold() not in _SIDE_FOLDERS)
        parts = [] if top else relative_folder.split("/")
        folder_platform = next((_subfolder_platform(part) for part in reversed(parts)
                                if _subfolder_platform(part)), None)
        for name in sorted(names):
            if name.startswith(".") or name.casefold().startswith("gamelist"):
                continue
            path = here / name
            try:
                status = path.stat()
            except OSError:
                continue
            yield (name if top else f"{relative_folder}/{name}"), path, status.st_size, status.st_mtime_ns, \
                folder_platform


def files_of(directory: DistributedFolder) -> list[str]:
    """The files of a distributed folder: those of its platform in the mixed folder."""
    return list(distribution(Path(directory)).platforms.get(directory.platform, []))


def is_mixed(directory: Path, key: str) -> bool:
    """A folder of no known system whose games belong to at least one platform of the table: shmups,
    collections. Folders of a known system (gamegear with a few .sms) are no mixed folders."""
    from workbench_db import plain_name
    from workbench_platforms import system_of

    if system_of(plain_name(key)) is not None or split_distributed(plain_name(key)):
        return False
    return bool(distribution(directory).platforms)


def unassignable_folder(directory: Path) -> bool:
    """A subfolder whose files fit no platform (collections/pacman: arcade sets only), Merkliste 91: none goes
    to a platform, and some stay out for a reason (arcade set, CD image, .bin ...)."""
    try:
        found = distribution(Path(directory))
    except OSError:
        return False
    return not found.platforms and bool(found.out)


def note_unassignable(collection, key: str, unassignable: bool) -> None:
    """Keeps in the database which subfolders are unassignable; when that changes, the list is written anew."""
    name = "unassignable|" + key
    if (collection.stamp(name) is not None) == unassignable:
        return
    with collection._db:
        if unassignable:
            collection._db.execute("INSERT OR REPLACE INTO stamps (name, stamp) VALUES (?, '1')", (name,))
        else:
            collection._db.execute("DELETE FROM stamps WHERE name = ?", (name,))
    _write_all(collection.root, collection)


def list_file(root: Path) -> Path:
    """Where the files that stay out are listed: in the game repository, named in the program's language."""
    from translations import tr
    from workbench_db import repository_of

    return repository_of(root).folder / tr("distribute.list_file")


def write_list(root: Path, entries) -> Path:
    """The list of the files that stay out (Merkliste 68, rule 11): one line each with the full path, the
    reason and the likely platform, tab-separated, for copying by hand. entries: (path, reason, platform)."""
    from translations import tr

    path = list_file(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [*tr("distribute.list_explanation").split("\n"), "", tr("distribute.list_heading")]
    for full, reason, platform in sorted(entries, key=lambda entry: str(entry[0]).casefold()):
        lines.append(f"{full}\t{tr('distribute.reason.' + reason)}\t{platform}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8-sig")
    return path


# j in the overview -------------------------------------------------------------------------------------------

def check(root: Path, key: str):
    """j on a folder: ("distributed", None) if it is spread already, ("mixed", Distribution) if it is a mixed
    folder, (None, None) else (then j merges as always)."""
    from workbench_db import Collection, folder_path, plain_name

    with Collection(root) as collection:
        if collection.is_distributed(key):
            return "distributed", None
        if collection.assigned_system(key) or collection.golden_name(key) or "/" in plain_name(key):
            return None, None
    directory = folder_path(root, key)
    if getattr(directory, "platform", None) or not directory.is_dir() or not is_mixed(directory, key):
        return None, None
    return "mixed", distribution(directory)


def question(root: Path, key: str, found: Distribution) -> str:
    """The question before spreading: what goes where, what stays out and why, and where the list will be."""
    from translations import tr
    from workbench_db import shown_key

    platforms = ", ".join(f"{platform} {len(names)}" for platform, names in
                          sorted(found.platforms.items(), key=lambda item: (-len(item[1]), item[0])))
    reasons = ", ".join(f"{tr('distribute.reason.' + reason)} {count}"
                        for reason, count in found.reasons().most_common())
    return tr("distribute.question", folder=shown_key(key), games=found.games, platforms=platforms,
              out=len(found.out), reasons=reasons or "-", file=list_file(root))


def spread(root: Path, key: str) -> tuple[int, int, Path]:
    """Yes to the question: the folder is spread over the platforms and left out itself (its earlier state is
    kept for taking it back); the list of what stays out is written anew. Returns (platforms, files out, list)."""
    from workbench_db import Collection, folder_path

    with Collection(root) as collection:
        before = 2 if collection.is_omitted(key) else int(collection.is_no_games(key))
        collection.set_stamp("distributed|" + key, str(before + 1))  # 1, 2, 3: not, no games, left out before
        if before != 2:
            collection.set_no_games(key, 2)
    found = distribution(folder_path(root, key))
    path = _write_all(root)
    return len(found.platforms), len(found.out), path


def take_back(root: Path, key: str) -> None:
    """j on a spread folder: no longer spread; it gets its state from before. Its platforms' files leave the
    folders they went into (the next overview drops them)."""
    from workbench_db import Collection

    with Collection(root) as collection:
        before = int(collection.stamp("distributed|" + key) or "3") - 1
        collection.set_distributed(key, False)
        collection.set_no_games(key, before)
    _write_all(root)


def _write_all(root: Path, collection=None) -> Path:
    """The list of what stays out of every spread folder and of every unassignable subfolder (Merkliste 91);
    none of either: the list goes. collection: one open already (the overview's)."""
    from workbench_db import Collection, folder_path

    if collection is None:
        with Collection(root) as opened:
            keys = opened.distributed() + opened.unassignable()
    else:
        keys = collection.distributed() + collection.unassignable()
    entries = []
    for key in keys:
        directory = folder_path(root, key)
        if directory.is_dir():
            entries += [(Path(directory) / name, reason, platform)
                        for name, reason, platform in distribution(directory).out]
    entries = list({str(entry[0]).casefold(): entry for entry in entries}.values())  # pacman in a spread folder too
    if not keys:
        path = list_file(root)
        path.unlink(missing_ok=True)
        return path
    return write_list(root, entries)
