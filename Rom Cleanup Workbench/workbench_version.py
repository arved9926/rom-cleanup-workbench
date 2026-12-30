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

"""Which version of the program this is, shown on the collection's page: "0.55 · Build 52" (Merkliste 254).

The build counts the commits since the last release, so it grows with every change. A release has none. It comes
from build.txt (an installed program, written by the installer's .spec), from the line git archive fills in below
(a copy or the ZIP file of GitHub), or from Git itself (a checkout).
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

VERSION = "0.55.2"  # the version being built; the release's tag is v + this

_ARCHIVED = "$Format:%(describe:tags=true)$"  # "v0.51.2-52-g1234567", see .gitattributes
_HERE = Path(__file__).resolve().parent


def describe(folder: Path = _HERE) -> str:
    """What Git calls this state: the last release, the commits since then and the commit; "" if unknown."""
    try:
        return (folder / "build.txt").read_text(encoding="utf-8").strip()
    except OSError:
        pass
    if not _ARCHIVED.startswith("$"):
        return _ARCHIVED
    if not ((folder / ".git").exists() or (folder.parent / ".git").exists()):
        return ""  # not asked in a folder that only happens to lie in somebody else's repository
    import subprocess

    try:
        done = subprocess.run(["git", "describe", "--tags", "--dirty=+"], cwd=folder, capture_output=True, text=True,
                              timeout=3, stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        return ""
    return done.stdout.strip() if done.returncode == 0 else ""


def version_text(described: str) -> str:
    """As "0.55 · Build 52", with a + for changes not committed yet; "0.55" for the release or an unknown state."""
    match = re.fullmatch(r".+-(\d+)-g[0-9a-f]+(\+?)", described)
    return f"{VERSION} · Build {match[1]}{match[2]}" if match else VERSION


@lru_cache(maxsize=1)
def program_version() -> str:
    return version_text(describe())
