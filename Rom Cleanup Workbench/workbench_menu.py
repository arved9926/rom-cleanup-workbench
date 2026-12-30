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

"""The AppImage puts itself into the menu of the Linux desktop (Merkliste 188): for this user only, without sudo.

The entry starts the AppImage where it lies. If it lies elsewhere at the next start, or a newer one is started,
the entry is set to that one; --remove-menu-entry takes it away again. Outside an AppImage nothing happens."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

NAME = "rom-cleanup-workbench"
_MARK = "X-RomCleanupWorkbench-AppImage="  # our own entry; one of install.sh (before 0.50.1) has none


def appimage() -> Path | None:
    """The running AppImage, None if the program runs in another way."""
    path = os.environ.get("APPIMAGE") if sys.platform.startswith("linux") else None
    return Path(path) if path and os.environ.get("APPDIR") else None


def _data_folder() -> Path:
    given = os.environ.get("XDG_DATA_HOME")
    return Path(given) if given else Path.home() / ".local" / "share"


def entry_file() -> Path:
    return _data_folder() / "applications" / f"{NAME}.desktop"


def icon_file() -> Path:
    return _data_folder() / "icons" / "hicolor" / "256x256" / "apps" / f"{NAME}.png"


def entered() -> str | None:
    """The AppImage the menu entry starts; None without an entry of ours."""
    try:
        lines = entry_file().read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return None
    return next((line[len(_MARK):] for line in lines if line.startswith(_MARK)), None)


def _exec_path(path: Path) -> str:
    """path as the Exec line of a .desktop file wants it: in quotes, % doubled; a backslash is escaped once for
    the quotes and once more for the file."""
    text = str(path)
    for sign in ("\\", '"', "`", "$"):
        text = text.replace(sign, "\\" + sign)
    return '"' + text.replace("\\", "\\\\").replace("%", "%%") + '"'


def add_entry() -> None:
    """Writes the menu entry and the icon for the running AppImage; OSError if that is not possible."""
    program, inside = appimage(), os.environ["APPDIR"]
    lines = []
    for line in (Path(inside) / f"{NAME}.desktop").read_text(encoding="utf-8").splitlines():
        if line.startswith(f"Exec={NAME}"):
            line = f"Exec={_exec_path(program)}" + line[len(f"Exec={NAME}"):]
        elif line == "Type=Application":
            line += f"\n{_MARK}{program}"
        lines.append(line)
    icon_file().parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(Path(inside) / f"{NAME}.png", icon_file())
    entry_file().parent.mkdir(parents=True, exist_ok=True)
    temporary = entry_file().with_name(entry_file().name + ".tmp")
    temporary.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    os.replace(temporary, entry_file())
    _tell_desktop()


def remove_entry() -> bool:
    """Takes the menu entry and the icon away; whether there was one."""
    there = entry_file().is_file()
    for path in (entry_file(), icon_file()):
        path.unlink(missing_ok=True)
    if there:
        _tell_desktop()
    return there


def follow() -> bool:
    """Sets an entry of ours to the AppImage that runs now (moved, or a new version); whether it did."""
    program = appimage()
    if program is None or entered() in (None, str(program)):
        return False
    try:
        add_entry()
    except OSError:
        return False
    return True


def system_environment() -> dict[str, str]:
    """The environment for a program of the system: it must not load the libraries packed with this one."""
    environment = dict(os.environ)
    original = environment.pop("LD_LIBRARY_PATH_ORIG", None)
    environment.pop("LD_LIBRARY_PATH", None)
    if original:
        environment["LD_LIBRARY_PATH"] = original
    return environment


def _tell_desktop() -> None:
    """Most desktops watch the folder themselves; update-desktop-database is asked where it exists. It must not
    load the libraries packed with this program."""
    tool = shutil.which("update-desktop-database")
    if tool is None:
        return
    try:
        subprocess.run([tool, str(entry_file().parent)], env=system_environment(), check=False, timeout=20,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        pass
