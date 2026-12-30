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

"""One program per game repository: a lock the operating system holds.

Two programs that build the same golden copy at once write each other's half copied file (.rcw-part) and put it
under the wrong name. So the first one keeps Database/.rcw-lock open and locked. The lock is the system's, not the
file's: it is gone as soon as the program ends, also after a crash or a power cut, and the file may stay. Where a
drive knows no locks, or the folder cannot be written, the program works without one, as it did before.
"""
from __future__ import annotations

import errno
import json
import os
import socket
from datetime import datetime
from pathlib import Path

LOCK_NAME = ".rcw-lock"
_FAR = 1 << 30  # Windows keeps a locked byte from being read: one far behind the text, as SQLite does it
_TAKEN = {errno.EWOULDBLOCK, errno.EAGAIN, errno.EACCES, errno.EDEADLK, getattr(errno, "EDEADLOCK", errno.EDEADLK)}
_held: dict[str, int] = {}  # Database folder -> the open file


def _lock(handle: int) -> bool:
    """True: ours. False: another program's. OSError: this drive knows no locks."""
    try:
        if os.name == "nt":
            import msvcrt

            os.lseek(handle, _FAR, os.SEEK_SET)
            msvcrt.locking(handle, msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as error:
        if error.errno in _TAKEN:
            return False
        raise
    return True


def _key(database: Path) -> str:
    return os.path.normcase(os.path.realpath(database))


def take(database: Path) -> dict | None:
    """Locks the game repository with this Database folder and lets go of the one before. None: it is ours, or
    there can be no lock here. Else what the other program wrote about itself ({} if that cannot be read)."""
    key = _key(database)
    if key in _held:
        return None
    path = Path(database) / LOCK_NAME
    try:
        handle = os.open(path, os.O_RDWR | os.O_CREAT | getattr(os, "O_BINARY", 0), 0o666)
    except OSError:
        release()
        return None  # read only: nothing can be written there anyway
    try:
        ours = _lock(handle)
    except OSError:
        os.close(handle)
        release()
        return None
    if not ours:
        os.close(handle)
        who = _who(path)
        # the same folder under another name (drive letter and \\\\server\\share): that is this program itself
        return None if _held and (who.get("computer"), who.get("process")) == (socket.gethostname(), os.getpid()) else who
    release()
    _held[key] = handle
    text = json.dumps({"computer": socket.gethostname(), "process": os.getpid(),
                       "since": datetime.now().isoformat(timespec="minutes")}).encode("utf-8")
    try:
        os.lseek(handle, 0, os.SEEK_SET)
        os.write(handle, text)
        os.ftruncate(handle, len(text))
    except OSError:
        pass  # only the message to the other program is poorer
    return None


def _who(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def release() -> None:
    """Lets go of the lock; closing the file is enough. The file stays: deleting it could take another's lock."""
    while _held:
        os.close(_held.popitem()[1])
