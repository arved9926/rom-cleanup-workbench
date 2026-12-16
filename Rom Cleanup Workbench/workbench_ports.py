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

"""The folder ports (Merkliste 144): its games are the start files (Quake.sh) beside folders with their data
(id1/PAK0.PAK). Only the start files count as games and stand in the gamelist.xml; the folders go into the golden
copy and the exports as they are, because the start files find their data only there."""

from __future__ import annotations

import os
from pathlib import Path, PurePosixPath

PORTS_NAMES = frozenset({"ports", "external - ports"})  # the second one on muOS
START_EXTENSIONS = frozenset({".sh", ".desktop", ".appimage", ".squashfs", ".app", ".exe", ".game", ".idtech",
                              ".phd", ".port", ".psx"})


def is_start_file(relative: str) -> bool:
    """A start file lies in ports itself, never in one of its folders (Cave_Story/Doukutsu.exe)."""
    from workbench_gamelist import is_frontend_helper, is_launcher

    return ("/" not in relative and PurePosixPath(relative).suffix.casefold() in START_EXTENSIONS
            and not relative.startswith(".") and not is_launcher(relative) and not is_frontend_helper(relative))


def ports_folder(directory) -> bool:
    """Whether directory is a ports folder with start files. One without any is read as every other folder."""
    if getattr(directory, "platform", None) or Path(directory).name.casefold() not in PORTS_NAMES:
        return False
    try:
        with os.scandir(directory) as entries:
            return any(is_start_file(entry.name) and entry.is_file() for entry in entries)
    except OSError:
        return False
