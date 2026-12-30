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

"""Parts shared by the window and the terminal version: the settings file, the views, sizes and folders.

Nothing here draws anything; both front ends show the same state in their own way.
"""

from __future__ import annotations

import json
import os
import string
import sys
from pathlib import Path

from translations import tr

CONFIG_FOLDER_VARIABLE = "ROM_CLEANUP_WORKBENCH_CONFIG"
CONTAINER_VARIABLE = "ROM_CLEANUP_WORKBENCH_CONTAINER"  # set by the Dockerfile


def in_container() -> bool:
    """Whether this is the program of our container image. The image says so itself: nothing is guessed."""
    return os.environ.get(CONTAINER_VARIABLE, "").strip() == "1"


APP_DATA_NAME = "Rom Cleanup Workbench"


def config_folder() -> Path:
    """Where the settings and redundanz_config.json are kept: next to the program, or the folder the
    environment variable ROM_CLEANUP_WORKBENCH_CONFIG names (the Docker container: the program lies in the
    image, its settings in a folder of the NAS, Merkliste 99). The Windows program (RomCleanupWorkbench.exe,
    Merkliste 114) lies in a folder of its installation: its settings go to %APPDATA%\\Rom Cleanup Workbench;
    the Linux program (Merkliste 116) keeps them in ~/.config/rom-cleanup-workbench (or $XDG_CONFIG_HOME).
    Without a redundanz_config.json there it starts with the defaults, as the script does."""
    value = os.environ.get(CONFIG_FOLDER_VARIABLE, "").strip()
    if value:
        return Path(value)
    if getattr(sys, "frozen", False):
        folder = _user_config_folder()
        folder.mkdir(parents=True, exist_ok=True)
        return folder
    return Path(__file__).parent


def _user_config_folder() -> Path:
    """The folder of the user's settings for a packaged program: Windows %APPDATA%, else the XDG folder."""
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA") or Path.home()) / APP_DATA_NAME
    base = os.environ.get("XDG_CONFIG_HOME", "").strip()
    return (Path(base) if base else Path.home() / ".config") / "rom-cleanup-workbench"


# A file of its own, so that the front ends do not rewrite the hand-maintained redundanz_config.json.
SETTINGS_PATH = config_folder() / "rom_cleanup_workbench_settings.json"
_CONFIRMED_KEY = "confirmed_save_files"
_COLLECTION_KEY = "last_collection"
_PRACTICE_KEY = "practice_folder"  # where the practice collection of the tutorial lies
_REPOSITORIES_KEY = "repositories"  # every game repository opened, for the menu of f
_HIDE_EMPTY_KEY = "hide_empty_folders"
_LIST_SORT_KEY = "list_sort"
_COMPACT_KEY = "only_game_names"
_GAMES_VIEW_KEY = "golden_games_view"  # the games of the golden copy as pictures or as a list
_CARD_KEY = "picture_size"
_SORT_KEY = "overview_sort"
_FONT_KEY = "font_size"
_MENU_KEY = "menu_entry_asked"  # the AppImage asked for its menu entry (Merkliste 188)


def format_kb(size: int | None) -> str:
    """Like Windows Explorer: Kilobytes rounded up, with the language's thousands separator."""
    if size is None:
        return "?"
    number = f"{-(-size // 1024):,}".replace(",", tr("number.thousands"))
    return f"{number} {tr('unit.kb')}"


def scan_share(number: int, count: int, done: int, total: int) -> tuple[float, int]:
    """The bar of a scan (value, maximum): it counts the platforms and moves on within one by its files, so that
    it runs through once (Merkliste 137). A scan of one platform counts that one's files."""
    if count <= 1:
        return done, max(total, 1)
    return number - 1 + min(done / max(total, 1), 1), count


def format_mb(size: int) -> str:
    """Megabytes, below one the kilobytes as format_kb has them, with the language's thousands separator:
    420,573 MB reads like a fraction in German (Merkliste 124)."""
    if size < 1024 * 1024:
        return format_kb(size)
    return f"{size / 1024 / 1024:,.0f}".replace(",", tr("number.thousands")) + f" {tr('unit.mb')}"


def _load_settings(path: Path) -> dict:
    """A missing or broken file means: The defaults apply."""
    try:
        with open(path, encoding="utf-8-sig") as handle:
            settings = json.load(handle)
    except (OSError, ValueError):
        return {}
    return settings if isinstance(settings, dict) else {}


def _save_settings(path: Path, **values) -> None:
    """Changes only the given entries, so that the view and the confirmed files do not overwrite each other."""
    settings = _load_settings(path)
    settings.update(values)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(settings, handle, indent=2)
        handle.write("\n")


def folder_line(directory: Path | None, collection_root: Path | None, empty: str = "window.no_folder",
                short: bool = False) -> str:
    """The folder in the title row: in the overview the game repository and its collection. short: only the folder
    (of the game repository in the overview), for the window's status row."""
    if directory is None:
        return tr(empty)
    if collection_root is not None and Path(directory) == Path(collection_root):
        from workbench_db import repository_of

        repository = repository_of(collection_root)
        if repository is not None:
            shown = repository.folder if repository.name == Path(repository.folder).name else \
                f"{repository.name} ({repository.folder})"
            if short:
                return str(shown)
            return tr("window.repository", folder=shown, originals=collection_root)
    return str(directory) if short else tr("window.folder", directory=directory)


def load_last_collection(path: Path) -> Path | None:
    """The folder opened last (a roms folder or any other); None if there is none or it is gone. Never the
    practice collection of the tutorial: in its place the first game repository of one's own (Merkliste 157)."""
    value = _load_settings(path).get(_COLLECTION_KEY)
    folder = Path(value) if isinstance(value, str) and value else None
    if folder is None or not folder.is_dir():
        return None
    if practice_settings_of(folder) is None:
        return folder
    return next((Path(repository.folder) for repository in known_repositories(path)
                 if practice_settings_of(repository.folder) is None), None)


def practice_settings_of(folder: Path) -> Path | None:
    """The settings of the tutorial where folder belongs to its practice collection, else None. The game
    repository may lie elsewhere: then its collection tells."""
    from make_tutorial_collection import practice_settings
    from workbench_db import read_repository

    repository = read_repository(folder)
    return practice_settings(folder) or (practice_settings(repository.originals) if repository is not None else None)


def load_practice(path: Path) -> Path | None:
    value = _load_settings(path).get(_PRACTICE_KEY)
    return Path(value) if isinstance(value, str) and value else None


def save_practice(path: Path, folder: Path) -> None:
    _save_settings(path, **{_PRACTICE_KEY: str(folder)})


def save_last_collection(path: Path, folder: Path) -> None:
    """Remembers the folder for the next start, and a game repository for the menu of f. The practice collection
    only gets into the menu: the normal start opens one's own (Merkliste 157)."""
    values = {_COLLECTION_KEY: str(folder)} if practice_settings_of(folder) is None else {}
    from workbench_db import is_repository

    if is_repository(folder):
        known = [entry for entry in _load_settings(path).get(_REPOSITORIES_KEY, []) if isinstance(entry, str)]
        if not any(Path(entry) == Path(folder) for entry in known):
            values[_REPOSITORIES_KEY] = known + [str(folder)]
    _save_settings(path, **values)


def known_repositories(path: Path) -> list:
    """The game repositories opened so far that are still there, as workbench_db.Repository."""
    from workbench_db import read_repository

    found = []
    for entry in _load_settings(path).get(_REPOSITORIES_KEY, []):
        repository = read_repository(Path(entry)) if isinstance(entry, str) else None
        if repository is not None and all(Path(other.folder) != Path(repository.folder) for other in found):
            found.append(repository)
    return found


def known_repository_of(path: Path, roms: Path):
    """The game repository opened last for this roms folder, wherever it lies; None if none is known (Merkliste 214)."""
    from workbench_db import _same_key

    return next((repository for repository in reversed(known_repositories(path))
                 if _same_key(repository.originals) == _same_key(roms)), None)


SORT_COLUMNS = ("platform", "files", "games", "marked", "removed", "complete", "verified")
_OLD_SORT_COLUMNS = {"info": "complete"}  # the name until 0.22


def load_overview_sort(path: Path) -> tuple[str, bool]:
    """The overview's order: (column, descending); by platform name, ascending, if none is stored."""
    value = _load_settings(path).get(_SORT_KEY)
    if isinstance(value, dict):
        column = _OLD_SORT_COLUMNS.get(value.get("column"), value.get("column"))
        if column in SORT_COLUMNS:
            return column, value.get("descending") is True
    return "platform", False


def save_overview_sort(path: Path, column: str, descending: bool) -> None:
    _save_settings(path, **{_SORT_KEY: {"column": column, "descending": bool(descending)}})


_LIST_ORDERS = ("name", "genre", "rating", "players", "year")


def load_list_sort(path: Path) -> str:
    """The order of the games in the list: "name" (the rules' order), "genre", "rating", "players", "year"."""
    value = _load_settings(path).get(_LIST_SORT_KEY)
    return value if value in _LIST_ORDERS else "name"


def save_list_sort(path: Path, order: str) -> None:
    _save_settings(path, **{_LIST_SORT_KEY: order if order in _LIST_ORDERS else "name"})


def load_compact(path: Path) -> bool:
    """Whether the list shows only the games' heading rows (z), without their files."""
    return _load_settings(path).get(_COMPACT_KEY) is True


def save_compact(path: Path, compact: bool) -> None:
    _save_settings(path, **{_COMPACT_KEY: bool(compact)})


def load_menu_asked(path: Path) -> bool:
    return _load_settings(path).get(_MENU_KEY) is True


def save_menu_asked(path: Path) -> None:
    _save_settings(path, **{_MENU_KEY: True})


def load_font_size(path: Path) -> int | None:
    """The window's font size chosen last; None without one."""
    value = _load_settings(path).get(_FONT_KEY)
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def save_font_size(path: Path, size: int) -> None:
    _save_settings(path, **{_FONT_KEY: int(size)})


def load_hide_empty(path: Path) -> bool:
    """Whether the overview hides folders without a game file."""
    return _load_settings(path).get(_HIDE_EMPTY_KEY) is True


def save_hide_empty(path: Path, hide: bool) -> None:
    _save_settings(path, **{_HIDE_EMPTY_KEY: bool(hide)})


def load_games_view(path: Path) -> str:
    """How the golden copy shows its games: "pictures" (as long as nobody chose) or "list"."""
    return "list" if _load_settings(path).get(_GAMES_VIEW_KEY) == "list" else "pictures"


def save_games_view(path: Path, view: str) -> None:
    _save_settings(path, **{_GAMES_VIEW_KEY: view})


CARD_SIZES = (13, 17, 22, 28, 36)  # the width of a card in digits of the window's font


def load_card_size(path: Path) -> int:
    """Which of CARD_SIZES."""
    size = _load_settings(path).get(_CARD_KEY)
    return size if isinstance(size, int) and not isinstance(size, bool) and 0 <= size < len(CARD_SIZES) else 2


def save_card_size(path: Path, size: int) -> None:
    _save_settings(path, **{_CARD_KEY: size})


def load_confirmed_saves(path: Path) -> dict[str, int]:
    """Status or save files confirmed when deleting: file key to size in bytes."""
    confirmed = _load_settings(path).get(_CONFIRMED_KEY)
    if not isinstance(confirmed, dict):
        return {}
    return {key: size for key, size in confirmed.items() if isinstance(size, int) and not isinstance(size, bool)}


def folder_to_create(text: str, parent: Path | None = None) -> Path | None:
    """The folder a typed path or name means, if it can be created: a whole path on a drive that is there, or with
    parent one plain name in it (Merkliste 229)."""
    text = text.strip().strip('"').strip()
    if not text:
        return None
    if parent is not None:
        if text in (".", "..") or any(sign in text for sign in '/\\:*?"<>|'):
            return None
        return Path(parent) / text
    folder = Path(text)
    return folder if folder.is_absolute() and Path(folder.anchor).is_dir() and not folder.exists() else None


def create_folder(folder: Path) -> str | None:
    """Creates it, with the folders above it; what went wrong, else None."""
    from translations import tr

    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        return tr("folder.create_failed", folder=folder, error=error.strerror or error)
    return None


def drives() -> list[Path]:
    """The drives of the computer, for example C:\\ and D:\\; on other systems only /."""
    if os.name != "nt":
        return [Path("/")]
    if hasattr(os, "listdrives"):  # Python 3.12 and newer
        try:
            return [Path(drive) for drive in os.listdrives()]
        except OSError:
            pass
    return [Path(f"{letter}:\\") for letter in string.ascii_uppercase if Path(f"{letter}:\\").exists()]


def files_in(folder: Path, suffixes) -> list[Path]:
    """The files with one of these suffixes (".zip"), sorted by name; an unreadable folder has none."""
    try:
        with os.scandir(folder) as entries:
            found = [Path(entry.path) for entry in entries
                     if Path(entry.name).suffix.casefold() in suffixes and not entry.name.startswith(".")
                     and entry.is_file()]
    except OSError:
        return []
    return sorted(found, key=lambda path: path.name.casefold())


def subfolders(folder: Path) -> list[Path]:
    """The visible subfolders, sorted like Windows Explorer; an unreadable folder has none."""
    try:
        entries = list(os.scandir(folder))
    except OSError:
        return []
    folders = []
    for entry in entries:
        try:
            if not entry.is_dir() or entry.name.startswith("."):
                continue
            attributes = getattr(entry.stat(), "st_file_attributes", 0)
        except OSError:
            continue
        if attributes & 0x6:  # FILE_ATTRIBUTE_HIDDEN or FILE_ATTRIBUTE_SYSTEM (Windows only)
            continue
        folders.append(Path(entry.path))
    return sorted(folders, key=lambda path: path.name.casefold())
