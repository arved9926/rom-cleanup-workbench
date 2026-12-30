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

"""The page "Devices" (projekte.md, P6, step 5): every target profile with its state, without a dry run.

A device is a target profile: a name, a system, a target and the rules which games go along. For each one the
program works out in the background whether its card or network drive is there (Merkliste 260), what the next
export would change and how full the card is. All of it is only read. The window and the terminal version share
this module; they look at Watch.version and draw what changed.
"""
from __future__ import annotations

import os
import re
import threading
import time
from dataclasses import dataclass, field, replace
from pathlib import Path, PurePosixPath

from translations import tr
from workbench_way import count, counted

CARD, DRIVE, NETWORK = "card", "drive", "network"
PATIENCE = 4.0  # seconds a network drive gets to answer; one that is switched off can take half a minute
EVERY = 5.0  # seconds between two looks whether the cards and drives are there


# Is it there? ------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Place:
    """The card or the drive a device's games go to."""

    kind: str
    name: str  # "E:", "\\\\nas\\share", the name of a mounted card

    def text(self) -> str:
        return tr(f"devices.place.{self.kind}", name=self.name)


def _mounts() -> dict[str, str]:
    """mount point -> file system, where the system tells."""
    try:
        with open("/proc/mounts", encoding="utf-8", errors="replace") as handle:
            lines = [line.split() for line in handle]
    except OSError:
        return {}
    return {re.sub(r"\\([0-7]{3})", lambda code: chr(int(code[1], 8)), parts[1]): parts[2]
            for parts in lines if len(parts) > 2}


_NETWORK_SYSTEMS = ("cifs", "smb", "nfs", "fuse.sshfs", "fuse.gvfs")
_MOUNT_FOLDERS = (("run", "media"), ("media",), ("mnt",), ("Volumes",))
_NAS_MOUNT_FOLDERS = (("run", "media"), ("media",), ("mnt", "disks"))  # /mnt/user and /mnt/tank are the NAS itself
_USB_SHARE = re.compile(r"volumeUSB\d+", re.IGNORECASE)  # Synology: /volumeUSB1/usbshare
_NO_PLACE = ("overlay", "tmpfs", "devtmpfs", "devpts", "proc", "sysfs", "mqueue", "cgroup", "cgroup2")


def not_mounted(folder: Path) -> bool:
    """In the container: whether folder lies in no folder the user gave it. What is written there is gone with the
    container. /volume1 is there as soon as /volume1/Games is given, and /volume1/Card beside it is not."""
    from workbench_state import in_container

    if not in_container():
        return False
    mounts = _mounts()
    if not mounts:
        return False  # the system does not tell: better no refusal than a wrong one
    path = Path(os.path.realpath(folder))
    mount = next((str(parent) for parent in (path, *path.parents) if str(parent) in mounts), "/")
    return mount == "/" or mounts[mount] in _NO_PLACE


def given_folders() -> list[Path]:
    """In the container: the folders the user gave it, without those that lie in another one; else none."""
    from workbench_state import config_folder, in_container

    if not in_container():
        return []
    folders = sorted(Path(mount) for mount, system in _mounts().items()
                     if mount != "/" and system not in _NO_PLACE and Path(mount) != config_folder()
                     and os.path.isdir(mount))
    return [folder for folder in folders if not any(other in folder.parents for other in folders)]


def _mount_folder(path: Path) -> Path | None:
    """The folder a card is mounted at on Linux and macOS: /media/me/CARD, /mnt/card, /Volumes/CARD."""
    from workbench_state import in_container

    parts = path.parts[1:]
    if len(parts) > 1 and _USB_SHARE.fullmatch(parts[0]):
        return Path(path.anchor, *parts[:2])
    for start in _NAS_MOUNT_FOLDERS if in_container() else _MOUNT_FOLDERS:
        if parts[:len(start)] == start:
            depth = len(start) + (2 if start[-1] == "media" and len(parts) > len(start) + 1 else 1)
            return Path(path.anchor, *parts[:depth]) if len(parts) >= len(start) + 1 else None
    return None


def place_of(target: Path) -> Place:
    """What the target lies on, by its path; asks the system, never the drive itself."""
    text = os.path.abspath(target)
    if os.name == "nt":
        drive = os.path.splitdrive(text)[0]
        if drive.startswith("\\\\"):
            return Place(NETWORK, drive)
        import ctypes

        kind = ctypes.windll.kernel32.GetDriveTypeW(drive + "\\")
        # 2: can be taken out, 4: network; 1: no such drive now, which is what a card taken out looks like
        return Place({2: CARD, 1: CARD, 4: NETWORK}.get(kind, DRIVE), drive)
    path, mounts = Path(text), _mounts()
    mount = next((str(folder) for folder in (path, *path.parents) if str(folder) in mounts), "/")
    if mounts.get(mount, "").startswith(_NETWORK_SYSTEMS):
        return Place(NETWORK, mount)
    folder = _mount_folder(path)
    return Place(CARD, folder.name) if folder is not None else Place(DRIVE, mount)


def _no_disk_question() -> None:
    """An empty card reader must not bring up Windows' own question for a disk, in this thread."""
    try:
        import ctypes

        ctypes.windll.kernel32.SetThreadErrorMode(1, None)
    except (AttributeError, OSError):
        pass


def _is_there(target: Path) -> bool:
    if os.name == "nt":
        _no_disk_question()
        return os.path.isdir(os.path.splitdrive(os.path.abspath(target))[0] + "\\")
    if not_mounted(target):
        return False
    folder = _mount_folder(Path(os.path.abspath(target)))
    if folder is None:
        # The export makes the folder with all above it; / alone is there for every wrong path.
        return any(os.path.isdir(folder) for folder in (target, *target.parents) if len(folder.parts) > 1)
    if not os.path.isdir(folder):
        return False
    # The empty folder a card or share is mounted at stays there without it.
    inside = [parent for parent in (target, *target.parents) if parent == folder or folder in parent.parents]
    return any(os.path.ismount(parent) for parent in inside) or bool(os.listdir(folder))


_asked: dict[str, threading.Thread] = {}


def reachable(target: Path, patience: float = PATIENCE) -> bool:
    """Whether the card is in or the drive answers. One that does not answer in time counts as not there, and is
    not asked again before that question came back."""
    key, answer = str(target), []
    before = _asked.get(key)
    if before is not None and before.is_alive():
        return False

    def ask() -> None:
        try:
            answer.append(_is_there(target))
        except OSError:
            answer.append(False)

    thread = _asked[key] = threading.Thread(target=ask, daemon=True)
    thread.start()
    thread.join(patience)
    return bool(answer and answer[0])


# Where the card is now (Merkliste 300) ------------------------------------------------------------------

def _root_of(folder: Path) -> Path | None:
    """What a card brings along: its drive, or the folder it is mounted at."""
    if os.name == "nt":
        return Path(os.path.splitdrive(os.path.abspath(folder))[0] + "\\")
    return _mount_folder(Path(os.path.abspath(folder)))


def _cards() -> list[Path]:
    """The roots of all that can be taken out and is there now. No fixed drive: a copy of a card may lie on it."""
    if os.name == "nt":
        import ctypes

        _no_disk_question()
        kernel = ctypes.windll.kernel32
        letters = kernel.GetLogicalDrives()
        roots = [f"{chr(65 + number)}:\\" for number in range(26) if letters >> number & 1]
        return [Path(drive) for drive in roots if kernel.GetDriveTypeW(drive) == 2]
    return [path for mount, system in _mounts().items()
            if not system.startswith(_NETWORK_SYSTEMS) and _mount_folder(path := Path(mount)) == path]


def _disk(root: Path) -> int | None:
    """The number of the disk a drive letter lies on: Windows gives each partition of a card a letter of its own."""
    if os.name != "nt":
        return None
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.CreateFileW.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                                   wintypes.DWORD, wintypes.HANDLE)
    kernel.DeviceIoControl.argtypes = (wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                                       ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p)
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    handle = kernel.CreateFileW("\\\\.\\" + str(root).rstrip("\\"), 0, 3, None, 3, 0, None)  # asks, opens nothing to read
    if handle in (None, ctypes.c_void_p(-1).value):
        return None
    try:
        number, got = (wintypes.DWORD * 3)(), wintypes.DWORD()  # type, disk, partition
        if not kernel.DeviceIoControl(handle, 0x2D1080, None, 0, number, ctypes.sizeof(number), ctypes.byref(got), None):
            return None
        return number[1]
    finally:
        kernel.CloseHandle(handle)


_glanced: dict[str, tuple] = {}


def _ident(folder: Path) -> str | None:
    """The ID in a folder; read again only when its file changed. Before anything is written it is read anew."""
    from workbench_cards import note_file, read_note

    path = note_file(folder)
    try:
        stat = path.stat() if path is not None else None
    except OSError:
        return None
    if stat is None:
        return None
    key, mark = str(path), (stat.st_mtime_ns, stat.st_size)
    if _glanced.get(key, (None,))[0] != mark:
        note = read_note(folder)
        _glanced[key] = (mark, note.ident if note is not None else None)
    return _glanced[key][1]


def _find(folder: Path, ident: str) -> Path:
    """The same folder on the card with this ID, wherever that is now; folder itself if no card or more than one
    has it (a copied card)."""
    if place_of(folder).kind == NETWORK or _ident(folder) == ident:
        return folder
    root = _root_of(folder)
    if root is None:
        return folder
    inside = Path(os.path.abspath(folder)).relative_to(root)
    found = [card / inside for card in _cards() if card != root and _ident(card / inside) == ident]
    return found[0] if len(found) == 1 else folder


def located(root: Path, profile):
    """The profile with its folders where its card is now: Windows may give a card another letter each time, but the
    card says whose it is. What is stored for the device stays."""
    from workbench_profiles import target_id

    if not profile.games_dir:
        return profile
    ident = target_id(root, profile)
    if ident is None:  # no export yet: only the folder tells
        return profile
    games = Path(profile.games_dir)
    moved = _find(games, ident)
    esde = Path(profile.esde_dir) if profile.esde_dir else None
    if esde is not None:
        if moved != games and _root_of(esde) == _root_of(games):
            esde = _root_of(moved) / Path(os.path.abspath(esde)).relative_to(_root_of(games))
        else:
            esde = _find(esde, ident)
    if moved == games and (esde is None or esde == Path(profile.esde_dir)):
        return profile
    return replace(profile, games_dir=str(moved), esde_dir=str(esde) if esde is not None else profile.esde_dir)


def beside(folder: Path) -> Path | None:
    """The folder with an ID on another partition of the card folder lies on: folder is then no card of its own."""
    if place_of(folder).kind != CARD:
        return None
    root = _root_of(folder)
    disk = _disk(root)
    if disk is None:
        return None
    for card in _cards():
        if card == root or _disk(card) != disk:
            continue
        try:
            folders = [card / Path(os.path.abspath(folder)).relative_to(root),
                       *(Path(entry.path) for entry in os.scandir(card) if entry.is_dir())]
        except OSError:
            continue
        found = next((path for path in folders if _ident(path) is not None), None)
        if found is not None:
            return found
    return None


def targets(root: Path, profile) -> list[Path]:
    """The folders that must be there for an export: the one for the games first."""
    from workbench_export import target_folder

    games = Path(profile.games_dir) if profile.games_dir else target_folder(root, profile.backend, profile.name)
    return [Path(folder) for folder in (games, profile.esde_dir) if folder]


# What the next export would change ---------------------------------------------------------------------

@dataclass
class Device:
    """What is known about one device; None is not known yet."""

    name: str
    target: str = ""
    place: Place | None = None
    online: bool | None = None
    checking: bool = True
    games: int | None = None  # that go along, with their platforms and bytes
    platforms: int = 0
    size: int = 0
    by_hand: tuple = (0, 0)  # (brought in, left out)
    new: set = field(default_factory=set)  # {(folder, rom)}
    changed: set = field(default_factory=set)
    removed: int = 0
    ident: str | None = None  # what the card says whose it is; not read over the network
    other: str = ""  # the device the card belongs to, if it is not this one (Merkliste 264)
    besides: bool = False  # nothing about the games, but descriptions or pictures change
    known: bool = False  # the target was compared
    problem: str | None = None
    last: float | None = None  # when an export wrote there last
    total: int | None = None  # the drive: all of it, free, and what the device's own files take
    free: int | None = None
    own: int = 0
    change: int = 0  # bytes the next export adds to them, less than 0: takes away
    taken: tuple = ()  # ((folder, rom), ...) of the games that go along, for the search

    @property
    def changes(self) -> int:
        return len(self.new) + len(self.changed) + self.removed

    @property
    def here(self) -> bool:
        """Its own card is in, not one of another device at the same place."""
        return bool(self.online) and not self.other

    @property
    def current(self) -> bool:
        return self.known and not self.problem and not self.changes and not self.besides

    @property
    def others(self) -> int:
        return max(self.total - self.free - self.own, 0) if self.total is not None else 0


def _compare(device: Device, plan) -> None:
    """What the plan of an export says about the games of the device."""
    copies, media = {}, {}
    for platform in plan.platforms:
        copies[platform.folder] = {relative for relative, _target in platform.copies}
        folder = plan.root / platform.folder
        media[platform.folder] = {os.path.normcase(os.path.relpath(source, folder))
                                  for source, _target, _convert in platform.media}
    replaced = {(platform.folder, relative) for platform in plan.platforms for relative in platform.replaced}
    for choice in plan.selection.taken() if plan.selection is not None else ():
        files = copies.get(choice.folder, set()).intersection(choice.files)
        key = (choice.folder, choice.rom)
        if choice.rom in files and (choice.folder, choice.rom) not in replaced or files and len(files) == len(
                choice.files) and not any((choice.folder, name) in replaced for name in files):
            device.new.add(key)
        elif files or any(os.path.normcase(os.path.normpath(path)) in media.get(choice.folder, ())
                          for path in choice.media):
            device.changed.add(key)
    device.removed = plan.going[0]
    device.besides = bool(plan.files or plan.deletions) and not device.changes


def _other(root: Path, profile) -> str:
    """The device whose card is in, if it is not this one's."""
    from workbench_cards import OTHER
    from workbench_export import card_of

    card = card_of(root, profile)
    return card.owner() or "?" if card.state == OTHER else ""


def check(root: Path, profile, config, progress=None, rows=None, patience: float = PATIENCE) -> Device:
    """The state of one device. rows: the overview's, so that it is not computed again."""
    from workbench_cards import note_file
    from workbench_export import _usage, export_plan
    from workbench_profiles import select

    profile = located(root, profile)
    folders = targets(root, profile)
    device = Device(profile.name)
    if folders:
        device.target, device.place = str(folders[0]), place_of(folders[0])
    device.online = bool(folders) and all(reachable(folder, patience) for folder in folders)
    device.ident = _ident(folders[0]) if device.online and device.place.kind != NETWORK else None
    device.other = _other(root, profile) if device.online else ""
    plan = None
    if device.here:
        plan = export_plan(root, profile.backend, config, progress, profile=profile, offer=False, rows=rows,
                           count_foreign=False)
    selection = plan.selection if plan is not None else None
    if selection is None:
        selection = select(root, profile, only_taken=True, progress=progress)
    taken = selection.taken()
    device.games, device.size = len(taken), selection.size()
    device.platforms = len({choice.folder for choice in taken})
    device.by_hand = selection.hand_counts()
    device.taken = tuple((choice.folder, choice.rom) for choice in taken)
    if plan is not None:
        device.problem = plan.problem
        _compare(device, plan)
        device.known = True
        try:
            device.last = note_file(plan.target).stat().st_mtime
        except (OSError, AttributeError):  # None: no export yet
            pass
        usage = _usage(plan.target)
        if usage is not None:
            device.total, device.free = usage.total, usage.free
        device.own, device.change = plan.held, plan.change
    device.checking = False
    return device


# All devices, in the background ------------------------------------------------------------------------

class _Stopped(Exception):
    pass


class Watch:
    """Looks after the devices of a collection in one thread: checks them one after another, then keeps looking
    whether their cards are in. Nobody is called; version grows with every change."""

    def __init__(self, root: Path, every: float = EVERY):
        self.root, self.every = Path(root), every
        self.devices: dict[str, Device] = {}
        self.version = 0
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._ending: threading.Thread | None = None  # told to end, perhaps still at work

    def _tell(self, device: Device) -> None:
        self.devices[device.name] = device
        self.version += 1

    def start(self, profiles, config, rows=None, only: str | None = None) -> None:
        """Checks all of them anew, or only one; what was known stands there meanwhile. Returns at once: the
        thread before is told to end, and the new one waits for it."""
        before = self.cancel()
        profiles, rows = list(profiles), list(rows) if rows is not None else None
        names = {profile.name for profile in profiles}
        self.devices = {name: device for name, device in self.devices.items() if name in names}
        waiting = []
        for profile in profiles:
            known = self.devices.get(profile.name)
            if only is None or profile.name == only or known is None or known.checking:
                waiting.append(profile)
                self.devices[profile.name] = replace(known, checking=True) if known is not None else Device(profile.name)
        if only is not None:
            waiting.sort(key=lambda profile: profile.name != only)
        self.version += 1
        stop = self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, args=(profiles, waiting, config, rows, stop, before),
                                        daemon=True)
        self._thread.start()

    def cancel(self) -> threading.Thread | None:
        """Tells the thread to end, and returns it."""
        self._stop.set()
        thread, self._thread = self._thread, None
        if thread is not None:
            self._ending = thread
        return self._ending

    def stop(self, patience: float | None = None) -> None:
        """Before anything is written: waits until the thread has no file open any more."""
        thread = self.cancel()
        if thread is not None:
            thread.join(patience)

    def _run(self, profiles, waiting, config, rows, stop, before) -> None:
        if before is not None:
            before.join()

        def progress(*_args) -> None:
            if stop.is_set():
                raise _Stopped

        def look(profile) -> None:
            progress()
            try:
                device = check(self.root, profile, config, progress, rows)
            except _Stopped:
                raise
            except Exception as error:  # one device with an error must not end the others
                device = Device(profile.name, checking=False, problem=str(error) or type(error).__name__,
                                online=self.devices[profile.name].online)
            progress()
            self._tell(device)

        try:
            for profile in profiles:  # first the quick answer: is it there?
                if self._online(profile, progress) and profile not in waiting:
                    waiting.append(profile)
            for profile in waiting:
                look(profile)
            while not stop.wait(self.every):
                for profile in profiles:
                    if self._online(profile, progress):
                        look(profile)
        except _Stopped:
            pass

    def _online(self, profile, progress) -> bool:
        """Notes whether the device is there now; True if it came, or another card is in at its place, and its target
        was not compared yet."""
        progress()
        profile = located(self.root, profile)
        folders = targets(self.root, profile)
        online = bool(folders) and all(reachable(folder) for folder in folders)
        progress()
        before = self.devices[profile.name]
        ident = _ident(folders[0]) if online and place_of(folders[0]).kind != NETWORK else None
        moved = bool(online and before.online and (str(folders[0]), ident) != (before.target, before.ident))
        if before.online != online or moved:
            other = _other(self.root, profile) if online else ""
            progress()
            self._tell(replace(before, online=online, ident=ident, known=before.known and online and not other, other=other,
                               target=str(folders[0]) if folders else "",
                               place=place_of(folders[0]) if folders else None,
                               checking=before.checking or online))
        return online and before.online is not None and (moved or not before.online)

    def alive(self) -> bool:
        """Whether a thread of it still runs, also one that was told to end."""
        return any(thread is not None and thread.is_alive() for thread in (self._thread, self._ending))

    def comparing(self) -> bool:
        """Whether a device is being compared, which can take a minute over the network (Merkliste 292)."""
        return self._thread is not None and any(device.checking for device in self.devices.values())

    def outdated(self) -> int:
        """How many devices an export would change, as far as that is known."""
        return sum(device.known and not device.current for device in self.devices.values())


_FOUND = 30  # so many games of a device the search shows below it


def find(devices, pattern: str) -> tuple[list, dict, int]:
    """What the search shows of [(profile, Device)]: (those with a fitting name, system or target or with a fitting
    game, name -> [(folder, rom)] of the games found, how many games that are in all)."""
    from workbench_export import backend_label
    from workbench_search import matcher

    fits = matcher(pattern)
    if fits is None:
        return list(devices), {}, 0
    shown, games, total = [], {}, 0
    for profile, device in devices:
        found = [(folder, rom) for folder, rom in device.taken if fits((PurePosixPath(rom).stem,))]
        total += len(found)
        if found:
            games[profile.name] = sorted(found, key=lambda game: (game[1].casefold(), game[0]))[:_FOUND]
        if found or fits((profile.name, backend_label(profile.backend), device.target)):
            shown.append((profile, device))
    return shown, games, total


# Texts -------------------------------------------------------------------------------------------------

def online_text(device: Device, ascii_only: bool = False) -> str:
    """The indicator: a full dot and the word, or an empty one (Merkliste 260)."""
    if device.online is None:
        return tr("devices.checking")
    dot = ("*" if device.here else "-") if ascii_only else ("●" if device.here else "○")
    return f'{dot} {tr("devices.other_card" if device.other else "devices.online" if device.online else "devices.offline")}'


OFFLINE, OTHER = "offline", "other"
_SIGNS = {NETWORK: "●", DRIVE: "●", CARD: "■", OTHER: "■", OFFLINE: "○"}
_PLAIN_SIGNS = {NETWORK: "*", DRIVE: "*", CARD: "#", OTHER: "!", OFFLINE: "-"}
_NAME = 14  # characters of a card's name in the table; the line below it has all of them


def connection(device: Device) -> str:
    """How a device is reached: over the network, by a card that is in or on a drive; else offline or the card of
    another one; "" until that is known (Merkliste 294)."""
    if device.online is None:
        return ""
    if not device.online:
        return OFFLINE
    return OTHER if device.other else device.place.kind if device.place is not None else DRIVE


def connection_text(device: Device) -> str:
    """The same in words: "in the network", "Card E:"."""
    kind = connection(device)
    if not kind:
        return tr("devices.checking")
    if kind in (OFFLINE, OTHER):
        return tr("devices.offline" if kind == OFFLINE else "devices.other_card")
    if kind == NETWORK:
        return tr("devices.network")
    name = device.place.name if device.place is not None else ""
    return tr(f"devices.place.{kind}", name=name if len(name) <= _NAME else name[:_NAME - 3] + "...").strip()


def sign(device: Device, ascii_only: bool = False) -> str:
    return (_PLAIN_SIGNS if ascii_only else _SIGNS).get(connection(device), "")


def reached_text(devices) -> str:
    """"3 in the network · 1 card": how many can be reached, and how."""
    kinds = [connection(device) for device in devices]
    return " · ".join(counted(f"devices.count.{kind}", kinds.count(kind)) for kind in (NETWORK, CARD, DRIVE)
                      if kind in kinds)


def state_text(device: Device, now=None) -> str:
    """now: the export that runs, if there is one."""
    if now is not None and not now.finished and now.name == device.name:
        return tr("devices.state.exporting")
    if device.online is False:
        return tr("devices.state.missing")
    if device.checking:
        return tr("devices.checking")
    if device.other:
        return tr("devices.other_card")
    if device.problem:
        return tr("devices.state.problem")
    if device.changes:
        return counted("devices.state.changes", device.changes)
    return tr("devices.state.besides" if device.besides else "devices.state.current")


def place_text(device: Device) -> str:
    """"Card E: found", at the right of the status line."""
    if device.place is None or device.online is None:
        return ""
    if device.other:
        return tr("devices.place.other", place=device.place.text(), owner=device.other)
    return tr("devices.place.found" if device.online else "devices.place.missing", place=device.place.text())


def status_text(device: Device) -> str:
    """"Handheld: 38 new, 5 changed, 12 dropped"."""
    if device.online and device.problem and not device.checking:
        return f"{device.name}: {device.problem.splitlines()[0]}"
    if not device.known or not device.changes:
        return f"{device.name}: {state_text(device)}"
    return tr("devices.status", name=device.name, new=count(len(device.new)), changed=count(len(device.changed)),
              removed=count(device.removed))


def gigabytes(size: int) -> str:
    """12.4 GB; small amounts as everywhere else."""
    from workbench_state import format_mb

    if size < 1024 ** 3:
        return format_mb(size)
    text = f"{size / 1024 ** 3:,.1f}".replace(",", " ").replace(".", tr("number.decimal"))
    return text.replace(" ", tr("number.thousands")) + " GB"


def rules(profile, device: Device) -> list[tuple[str, str]]:
    """What goes along, one line for each rule the device has."""
    from workbench_export import composes

    everything = tr("devices.rule.all")
    lines = [(tr("devices.rule.platforms"), ", ".join(profile.platforms) or everything), *_rules_besides(profile)]
    lines.insert(-1 if profile.metadata else len(lines), (tr("devices.rule.rating"), tr(
        "devices.rule.stars", stars=f"{profile.min_stars:g}") if profile.min_stars else everything))
    lines += _checked(profile)
    lines.append((tr("devices.rule.transfer"), _transferred(profile)))
    if composes(profile):
        lines.append((tr("profile.field.composed"), tr("profile.composed")))
    if profile.max_bytes:
        lines.append((tr("devices.rule.size"), gigabytes(profile.max_bytes)))
    if any(device.by_hand):
        lines.append((tr("devices.rule.by_hand"), tr("devices.by_hand", brought=count(device.by_hand[0]),
                                                     left_out=count(device.by_hand[1]))))
    return lines


def _rules_besides(profile) -> list[tuple[str, str]]:
    """The rules few devices have: the years, the genres and what a game must have."""
    from workbench_genres import short_name

    lines = []
    if profile.year_from or profile.year_to:
        lines.append((tr("devices.rule.years"), f"{profile.year_from or ''}–{profile.year_to or ''}"))
    if profile.genres:
        lines.append((tr("devices.rule.genres"), ", ".join(short_name(number) for number in profile.genres)))
    if profile.metadata:
        lines.append((tr("devices.rule.only_with"), ", ".join(tr(f"profile.metadata.{name}") for name in profile.metadata)))
    return lines


def _checked(profile) -> list[tuple[str, str]]:
    return [(tr("profile.field.checked"), tr(f"profile.checked.{profile.checked}"))] if profile.checked else []


def _transferred(profile) -> str:
    """Whichever list is shorter: what stays behind, or what goes along (Merkliste 317)."""
    from workbench_profiles import TRANSFERS

    if not profile.leave_out:
        return tr("devices.rule.everything")
    kept = [name for name in TRANSFERS if name not in profile.leave_out]
    if not kept:
        return tr("devices.rule.name_only")
    only = len(kept) < len(profile.leave_out)
    return tr("devices.rule.only" if only else "devices.rule.without",
              what=", ".join(tr(f"profile.transfer.{name}") for name in (kept if only else profile.leave_out)))


def form_text(profile, group: str) -> str:
    """What is chosen in a closed part of the terminal's form, "more" or "transfer"."""
    if group == "transfer":
        from workbench_export import composes

        return _transferred(profile) + (" · " + tr("profile.composed") if composes(profile) else "")
    lines = _rules_besides(profile)
    if profile.platforms:
        lines.insert(0, (tr("devices.rule.platforms"), ", ".join(profile.platforms)))
    if profile.doubles:
        lines.append((tr("profile.field.doubles"), tr(f"profile.doubles.{profile.doubles}")))
    lines += _checked(profile)
    return " · ".join(f"{name}: {value}" for name, value in lines) or tr("devices.form.none")


def next_title(device: Device, now=None) -> str:
    """The title above next_export; now: the export of this device that runs, for which the numbers were made."""
    return tr("devices.this" if now is not None and (not now.finished or device.checking) else "devices.next")


def next_export(device: Device) -> list[tuple[str, str]]:
    """What the next export would do, and when the last one was. A line without a name is a warning, in red."""
    if device.online is False:
        return [(tr("devices.column.state"), place_text(device)), (tr("devices.next.how"), tr("devices.next.connect"))]
    if device.other:
        return [("", place_text(device)), ("", tr("devices.next.refused"))]  # Merkliste 299
    if not device.known:
        return [(tr("devices.column.state"), state_text(device))]
    lines = [(tr("devices.next.new"), counted("way.games", len(device.new))),
             (tr("devices.next.changed"), counted("way.games", len(device.changed))),
             (tr("devices.next.removed"), counted("way.games", device.removed))]
    if device.besides:
        lines.append((tr("devices.next.besides"), tr("devices.state.besides")))
    lines.append((tr("devices.next.last"), time.strftime(tr("devices.time"), time.localtime(device.last))
                  if device.last else tr("devices.never")))
    return lines


# An export that runs (Merkliste 287) -------------------------------------------------------------------

def export_title(now) -> str:
    """"Export running · old files are deleted"; once it is over: "Export finished · 17:52"."""
    at = time.strftime(tr("devices.clock"), time.localtime(now.finished)) if now.finished else ""
    return tr(f"devices.now.{now.step}", time=at)


def export_rows(now) -> list[tuple[str, float | None, str, str]]:
    """[(name, share done or None once it is over, files, bytes)] for what is deleted and what is transferred."""
    rows = []
    if now.held is None:  # the folders are emptied and compared first
        return rows
    for name, done, total, size, whole in (
            ("deleted", now.deleted, now.to_delete, now.deleted_size, now.delete_size),
            ("transferred", now.copied, now.to_copy, now.copied_size, now.copy_size)):
        if not total:
            continue
        if now.finished and done == total:
            files, amount, share = counted("devices.now.files", done), gigabytes(size), None
        else:
            files = tr("devices.now.files_of", done=count(done), total=count(total))
            amount = tr("devices.now.of", done=gigabytes(min(size, whole)), total=gigabytes(whole))
            share = None if now.finished else done / total
        rows.append((tr(f"devices.now.{name}"), share, files, amount))
    return rows


def export_lines(now) -> list[tuple[str, str]]:
    """What stands below them: the platform at work and the time left; at the end the errors."""
    errors = (tr("devices.now.errors"), count(now.errors) if now.errors else tr("devices.now.none"))
    if now.finished:
        return [errors]
    lines = [(tr("devices.now.current"), now.current or "...")]
    if now.held is not None:
        lines.append((tr("devices.now.left"), now.left or "..."))
    return lines + ([errors] if now.errors else [])


def during_export(device: Device, now) -> Device:
    """The device as full as it is by now: what was deleted is free, what was transferred is not. It ends where
    after_export said it would."""
    if now.held is None or now.free is None or device.total is None:
        return device
    share = min(now.copied_size / now.copy_size, 1.0) if now.copy_size else float(now.finished is not None)
    change = round((now.change + now.delete_size) * share) - now.deleted_size
    return replace(device, own=max(now.held + change, 0), free=min(max(now.free - change, 0), device.total))


def spaces(device: Device, now) -> tuple[Device, Device | None]:
    """The two bars: how full the drive is, and how full it will be after the next export. now: the export of this
    device, or None; while it runs, and until the device was compared again, the first moves towards the second
    (Merkliste 289)."""
    if now is None or now.held is None or now.free is None or now.finished and not device.checking:
        return device, after_export(device)
    if device.total is None:
        return device, None
    return during_export(device, now), replace(device, own=max(now.held + now.change, 0),
                                               free=min(max(now.free - now.change, 0), device.total))


def bar(device: Device) -> tuple[float, float]:
    """The shares of the drive this device and the other files take, 0 to 1."""
    if not device.total:
        return 0.0, 0.0
    own = min(device.own / device.total, 1.0)
    return own, min(device.others / device.total, 1.0 - own)


def after_export(device: Device) -> Device | None:
    """The device as full as it will be after the next export; None if that changes nothing or is not known
    (Merkliste 285)."""
    if not device.known or device.problem or device.current or device.total is None or device.free is None:
        return None
    return replace(device, own=max(device.own + device.change, 0),
                   free=min(max(device.free - device.change, 0), device.total))


def legend(device: Device) -> list[str]:
    return [tr("devices.bar.own", size=gigabytes(device.own)), tr("devices.bar.others", size=gigabytes(device.others)),
            tr("devices.bar.free", size=gigabytes(device.free or 0))]


# The games of a device ---------------------------------------------------------------------------------

def device_page(root: Path, profile, device: Device | None = None, progress=None):
    """All games of the golden copy with what the device does with them: a page as golden_page makes it."""
    from workbench_golden import golden_page
    from workbench_profiles import select

    selection = select(root, profile, progress=progress)
    page = golden_page(root, None, selection=selection)
    page.title, page.subtitle, page.device = profile.name, "", True
    mark_games(page, device)
    return page


def mark_games(page, device: Device | None) -> None:
    known = device is not None and device.known
    for game in page.games:
        key = (game.folder, game.choice.rom) if game.choice is not None else None
        game.on_device = ("new" if key in device.new else "changed" if key in device.changed else None) if known else None


def goes_along(game) -> bool:
    return game.choice is not None and game.choice.reason is None and not game.locked


def game_text(game) -> str:
    """The column "On the device": whether the game goes along, or why not."""
    if game.locked:
        return tr("devices.game.locked")
    if game.choice is None:
        return ""
    if game.choice.by_hand is not None:
        return tr("devices.game.hand_in" if game.choice.reason is None else "devices.game.hand_out")
    if game.choice.reason is not None:
        return tr(f"devices.game.{game.choice.reason}")
    return tr(f"devices.game.{game.on_device or 'goes'}")


def going_text(page) -> tuple[str, str]:
    """The status line of the page: "1,842 games on 4 platforms go along", "12.4 GB of at most 32 GB"."""
    selection = page.selection
    taken = selection.taken()
    size, most = gigabytes(selection.size()), selection.profile.max_bytes
    return (tr("devices.going", games=counted("way.games", len(taken)),
               platforms=counted("way.platforms", len({choice.folder for choice in taken}))),
            tr("devices.size_of", size=size, max=gigabytes(most)) if most else size)
