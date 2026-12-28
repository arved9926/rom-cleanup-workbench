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

"""The program's own font, Share Tech Mono (Merkliste 202), for the window under Windows and Linux.

It comes with the program (folder fonts, with its license, SIL Open Font License 1.1) and is made known to this
program only: nothing is installed on the computer. Characters it lacks (stars, Japanese) come from the system.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

FAMILY = "Share Tech Mono"
FOLDER = Path(__file__).parent / "fonts"
_FILE = FOLDER / "ShareTechMono-Regular.ttf"
_CONFIG = "FONTCONFIG_FILE"
_registered = False


def register() -> bool:
    """Before the window is made: the font is known to Tk in this program. False: Tk takes a substitute."""
    global _registered
    if _registered:
        return True
    if not _FILE.is_file():
        return False
    try:
        _registered = _register_windows() if sys.platform == "win32" else _register_linux()
    except (AttributeError, OSError):
        return False
    return _registered


def _register_windows() -> bool:
    import ctypes

    private = 0x10  # FR_PRIVATE: only for this program, gone when it ends
    return bool(ctypes.windll.gdi32.AddFontResourceExW(str(_FILE), private, 0))


def _register_linux() -> bool:
    """fontconfig reads its configuration when Tk asks for the first font: the system's, and our folder too."""
    import tempfile
    from xml.sax.saxutils import escape

    if os.environ.get(_CONFIG):
        system = os.environ[_CONFIG]
    else:
        system = "/etc/fonts/fonts.conf"
    folder = Path(tempfile.gettempdir()) / f"rom-cleanup-workbench-fonts-{os.getuid()}"
    folder.mkdir(mode=0o700, exist_ok=True)
    if folder.is_symlink() or folder.stat().st_uid != os.getuid():
        return False  # somebody else's folder of that name
    config = folder / "fonts.conf"
    config.write_text(
        '<?xml version="1.0"?>\n<!DOCTYPE fontconfig SYSTEM "fonts.dtd">\n<fontconfig>\n'
        f'  <include ignore_missing="yes">{escape(system)}</include>\n  <dir>{escape(str(FOLDER))}</dir>\n'
        "</fontconfig>\n", encoding="utf-8")
    os.environ[_CONFIG] = str(config)
    _register_linux.before = None if system == "/etc/fonts/fonts.conf" else system
    return True


def loaded() -> None:
    """Once Tk has its fonts: programs started from here (the file manager) get the environment as it was."""
    if sys.platform != "win32" and hasattr(_register_linux, "before"):
        before = _register_linux.before
        if before is None:
            os.environ.pop(_CONFIG, None)
        else:
            os.environ[_CONFIG] = before
