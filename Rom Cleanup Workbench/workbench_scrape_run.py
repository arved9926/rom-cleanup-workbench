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

"""A run over many games with ScreenScraper (Merkliste 163, docs/screenscraper-plan.md): the account, what the user
wants filled, which games lack something, the run itself and its report; the search for one game by its name, and
taking back everything that came from there. Nothing here draws anything.

The user's password lies encrypted in a file of its own in the settings folder (Windows: only this user can read
it; elsewhere the file is readable for the user alone), never in the game repository. The program's own
credentials come with the packages; they are not in the source.
"""
from __future__ import annotations

import base64
import html
import importlib
import json
import os
import re
import sys
import threading
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path, PurePosixPath

from rom_cleanup_workbench import parse_tag_groups
from translations import LANGUAGES, current_language, tr
from workbench_enrich import DONOR, is_arcade_folder
from workbench_scrape import DEFAULT_WANTED, FIELDS, MEDIA, SOURCE, Gift, fill, find, kept, media_folder, missing, \
    region_codes, system_number, translate
from workbench_screenscraper import BAD_ANSWER, BAD_REQUEST, OFFLINE, Answer, AnswerStore, Client, Limits, Login, \
    ScreenScraperError, Stopped
from workbench_state import _load_settings, _save_settings

# The program's credentials ---------------------------------------------------------------------------

DEVELOPER_VARIABLE = "ROM_CLEANUP_WORKBENCH_SCREENSCRAPER"  # for a start from the source: the file with them
DEVELOPER_MODULE = "workbench_access"  # only in the packages: made by installer/developer_access.py


def developer_login() -> Login | None:
    """The credentials of the program itself; None if this copy of it has none (a start from the source).

    The file the variable names holds lines "devid = ..." and "devpassword = ..."."""
    named = os.environ.get(DEVELOPER_VARIABLE, "").strip()
    if not named:
        return _packed_login()
    values = {}
    try:
        for line in Path(named).read_text(encoding="utf-8-sig").splitlines():
            key, equals, value = line.partition("=")
            if equals and not key.lstrip().startswith("#"):
                values[key.strip()] = value.strip()
    except (OSError, ValueError):
        return None
    if not values.get("devid") or not values.get("devpassword"):
        return None
    return Login(values["devid"], values["devpassword"])


def _packed_login() -> Login | None:
    """The credentials the packages bring along, masked (Merkliste 172)."""
    try:
        packed = importlib.import_module(DEVELOPER_MODULE)
    except ImportError:
        return None
    pairs = zip(bytes.fromhex(packed.DATA), bytes.fromhex(packed.MASK))
    name, _, password = bytes(a ^ b for a, b in pairs).decode("utf-8").partition("\n")
    return Login(name, password)


# The user's account ----------------------------------------------------------------------------------

ACCOUNT_FILE = "rom_cleanup_workbench_screenscraper.json"


def load_account(settings_path: Path) -> Login | None:
    """The account saved; None without one, or if its password cannot be read (another user's, say)."""
    values = _load_settings(Path(settings_path).with_name(ACCOUNT_FILE))
    name, password = values.get("name"), values.get("password")
    if not isinstance(name, str) or not isinstance(password, str) or not name:
        return None
    try:
        text = _unprotect(base64.b64decode(password)).decode("utf-8")
    except (OSError, ValueError):
        return None
    return Login(name, text) if text else None


def save_account(settings_path: Path, account: Login | None) -> None:
    """None forgets the account."""
    path = Path(settings_path).with_name(ACCOUNT_FILE)
    if account is None:
        path.unlink(missing_ok=True)
        return
    password = base64.b64encode(_protect(account.password.encode("utf-8"))).decode("ascii")
    partial = path.with_name(path.name + ".part")
    partial.unlink(missing_ok=True)
    with open(os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as handle:
        json.dump({"name": account.name, "password": password}, handle, indent=2)
        handle.write("\n")
    os.replace(partial, path)


def _protect(data: bytes) -> bytes:
    return _windows_protection("CryptProtectData", data) if sys.platform == "win32" else data


def _unprotect(data: bytes) -> bytes:
    return _windows_protection("CryptUnprotectData", data) if sys.platform == "win32" else data


def _windows_protection(function: str, data: bytes) -> bytes:
    """Windows encrypts for the user who is logged on (DPAPI): copied to another computer the file is useless."""
    import ctypes
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_char))]

    buffer = ctypes.create_string_buffer(data, len(data))
    source, result = Blob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char))), Blob()
    call = getattr(ctypes.WinDLL("crypt32", use_last_error=True), function)
    if not call(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(result)):  # 1: never ask
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return ctypes.string_at(result.data, result.size)
    finally:
        free = ctypes.WinDLL("kernel32").LocalFree
        free.argtypes = [ctypes.c_void_p]
        free(ctypes.cast(result.data, ctypes.c_void_p))


# What the user wants ---------------------------------------------------------------------------------

_SETTINGS_KEY = "screenscraper"
CATEGORIES = {"boxart": ("boxart", "box", "cover"), "wheel": ("wheel", "logo", "marquee")}  # the first is shown


def load_choice(settings_path: Path) -> tuple[frozenset, str | None]:
    """(the fields and media to fill, the language of the descriptions); None: the program's language."""
    values = _load_settings(Path(settings_path)).get(_SETTINGS_KEY)
    values = values if isinstance(values, dict) else {}
    wanted, language = values.get("wanted"), values.get("language")
    if isinstance(wanted, list):
        wanted = frozenset(name for name in (*FIELDS, *MEDIA) if name in wanted)
    else:
        wanted = DEFAULT_WANTED
    return wanted, language if isinstance(language, str) and language in LANGUAGES else None


def load_check(settings_path: Path) -> bool:
    """Whether box art and logos are looked at and fetched anew if they show something else (workbench_picture)."""
    from workbench_picture import there

    values = _load_settings(Path(settings_path)).get(_SETTINGS_KEY)
    return there() and isinstance(values, dict) and values.get("check_pictures") is True


def save_choice(settings_path: Path, wanted, language: str | None, check: bool = False) -> None:
    _save_settings(Path(settings_path), **{_SETTINGS_KEY: {
        "wanted": [name for name in (*FIELDS, *MEDIA) if name in wanted], "language": language,
        **({"check_pictures": True} if check else {})}})


def languages_of(language: str | None) -> list[str]:
    return list(dict.fromkeys([language or current_language(), "en"]))


def shown_name(name: str) -> str:
    """The name of a field or medium, as the settings and the report show it."""
    return tr(f"game.field.{name}" if name in FIELDS else f"scrape.media.{name}")


# Which games lack something ---------------------------------------------------------------------------

# Seconds, seen 2026-12-18 with a normal account (128 KB a second): an answer, then each medium.
_ANSWER_TIME = 3
_MEDIUM_TIME = {"boxart": 3, "video": 15, "image": 2, "wheel": 2, "manual": 40}
_HACK = re.compile(r"hack.*|h\d*[a-z]?|t[+-].*|trad.*", re.IGNORECASE)


@dataclass
class Job:
    """A game that lacks something ScreenScraper may have."""

    folder: str  # the platform folder its entry belongs to
    rom: str  # as its entry names it
    file: str  # as the scan names it
    path: Path
    system: int
    arcade: bool
    members: list | None
    sha256: str | None
    stamp: tuple  # (size, change time) of the file
    info: dict | None  # what is known of it, with what its other versions hand over
    gaps: list
    requests: int  # about so many
    seconds: int
    later: tuple = ()  # the order: known releases first, hacks last


@dataclass
class ScrapePlan:
    root: Path
    wanted: frozenset
    languages: list
    jobs: list = field(default_factory=list)
    not_ready: list = field(default_factory=list)  # folders never scanned, or changed since
    no_system: list = field(default_factory=list)  # folders of no system there
    known_gaps: int = 0  # games with gaps ScreenScraper has nothing for, by the kept answers
    limits: Limits | None = None
    looking: object = None  # progress(platform, number, count) while pictures are looked at; None: they are not

    @property
    def requests(self) -> int:
        return sum(job.requests for job in self.jobs)

    def message(self) -> str:
        """The question before the run."""
        lines = [tr("scrape.question", count=_number(len(self.jobs)))]
        seconds = sum(job.seconds for job in self.jobs) / (self.limits.at_once if self.limits is not None else 1)
        lines.append(tr("scrape.cost", requests=_number(self.requests), span=_span(seconds)))
        if self.limits is not None and self.limits.per_day is not None:
            free = free_today(self.limits)
            lines.append(tr("scrape.free", free=_number(free), limit=_number(self.limits.per_day)))
            if free < self.requests:
                lines.append(tr("scrape.not_enough"))
        lacking = Counter(gap for job in self.jobs for gap in job.gaps)
        lines += ["", tr("scrape.lacking")]
        lines += [f"  {shown_name(name)}: {_number(lacking[name])}" for name in (*FIELDS, *MEDIA) if lacking[name]]
        if doubted := sum(bool((job.info or {}).get("doubted")) for job in self.jobs):
            lines.append(tr("scrape.doubted", count=_number(doubted)))
        lines += ["", tr("scrape.platforms")]
        lines += [f"  {_shown(folder)}: {_number(count)}"
                  for folder, count in sorted(Counter(job.folder for job in self.jobs).items())]
        return "\n".join(lines + self.left_out())

    def left_out(self) -> list[str]:
        lines = []
        if self.known_gaps:
            lines += ["", tr("scrape.known_gaps", count=_number(self.known_gaps))]
        if self.not_ready:
            lines += ["", tr("scrape.not_ready", names=", ".join(map(_shown, self.not_ready)))]
        if self.no_system:
            lines += ["", tr("scrape.no_system", names=", ".join(map(_shown, self.no_system)))]
        return lines


def free_today(limits: Limits) -> int:
    return max(0, (limits.per_day or 0) - limits.today)


def _used_today(limits: Limits) -> str:
    """The end of the progress line: what ScreenScraper counted today; nothing before it told the account's limit."""
    if limits.per_day is None:
        return ""
    return tr("scrape.running_today", used=_number(limits.today), limit=_number(limits.per_day))


def _number(value: int) -> str:
    return f"{value:,}".replace(",", tr("number.thousands"))


def _shown(folder: str) -> str:
    from workbench_db import shown_key

    return shown_key(folder)


def _span(seconds: float) -> str:
    if seconds < 3600:
        return tr("time.minutes", minutes=max(1, round(seconds / 60)))
    hours, minutes = divmod(round(seconds / 60), 60)
    return tr("time.hours", hours=hours, minutes=minutes)


def scrape_plan(root: Path, config, wanted, languages: list[str], only: str | None = None, progress=None,
                now=None, looking=None) -> ScrapePlan:
    """The kept games of the collection that lack something of wanted. only: one folder of the golden copy.
    Reads only the database and asks ScreenScraper nothing. progress(platform, number, count). looking: the same
    for the pictures; if given, box art and logos are looked at, and one that shows something else is a gap."""
    from workbench_db import (
        CHANGED, NO_GAMES_STATES, NOT_SCANNED, Collection, golden_target, open_platform, folder_path, overview,
        with_own_settings,
    )

    root = Path(root)
    plan = ScrapePlan(root, frozenset(wanted), languages, looking=looking)
    rows = [row for row in overview(root, config) if not row.merged_into and not row.parent
            and row.state not in NO_GAMES_STATES and (row.has_games or row.sources)]
    rows = [row for row in rows if only is None or golden_target(row) == only]
    for number, row in enumerate(rows, 1):
        if progress:
            progress(row.folder, number, len(rows))
        if row.state in (NOT_SCANNED, CHANGED):
            plan.not_ready.append(row.folder)
            continue
        with Collection(root) as collection:
            own_config = with_own_settings(config, collection.own_config(row.folder))
        results = open_platform(root, folder_path(root, row.folder), own_config)
        with Collection(root) as collection:
            _plan_platform(plan, collection, [row.folder, *row.sources], results, own_config, now)
    plan.jobs.sort(key=lambda job: job.later)  # stable: otherwise platform by platform
    return plan


def prepare_run(root: Path, config, client: Client, wanted, language: str | None, only: str | None,
                report, check: bool = False) -> ScrapePlan | None:
    """The plan with what the account still allows today; None if stopped. report(text, done, total) tells the
    progress; ValueError with the text to show if ScreenScraper refuses. check: look at the pictures too."""
    def looking(platform: str, number: int, count: int) -> None:
        if client.stopped:
            raise Stopped
        report(tr("scrape.looking", platform=_shown(platform), number=_number(number), count=_number(count)), number, count)


    try:
        client.account()
    except Stopped:
        return None
    except ScreenScraperError as error:
        raise ValueError(error_text(error.kind)) from None
    try:
        plan = scrape_plan(root, config, wanted, languages_of(language), only, lambda platform, number, count: report(
            tr("scrape.planning", platform=platform, number=number, count=count), number, count),
            looking=looking if check else None)
    except Stopped:
        return None
    plan.limits = client.limits
    return plan


def _plan_platform(plan: ScrapePlan, collection, members: list[str], results, config, now) -> None:
    from workbench_gamelist import is_side_file
    from workbench_golden import _heirs
    from workbench_ports import ports_folder
    from workbench_profiles import games_parts
    from workbench_db import folder_path, is_document

    store = AnswerStore(collection)
    heirs = _heirs(plan.root, results, members)
    kept_files = {_path_key(entry.path) for result in results for entry in result.keep}
    infos = {folder: collection.game_info(folder) for folder in members}
    by_rom = {folder: {rom.casefold(): info for rom, info in infos[folder].items()} for folder in members}
    doubts = _Doubts(plan, collection, members, infos, kept_files) if plan.looking else None
    for folder in members:
        directory = folder_path(plan.root, folder)
        system = system_number(folder, collection.assigned_system(folder))
        if system is None or ports_folder(directory):
            plan.no_system.append(folder)
            continue
        arcade = is_arcade_folder(folder)
        facts = collection.load_facts(folder) or []
        # A game of several files is asked for once (Merkliste 179): by its .m3u, without one by its .cue.
        parts = games_parts(directory, [item.name for item in facts if _path_key(directory / item.name) in kept_files])
        belongs = {name for names in parts.values() for name in names}
        sheets = [str(PurePosixPath(item.name).with_suffix("")).casefold() for item in facts
                  if PurePosixPath(item.name).suffix.casefold() in _SHEETS]
        for item in facts:
            path = directory / item.name
            if _path_key(path) not in kept_files or is_side_file(item.name) or is_document(item.name) \
                    or item.name in belongs \
                    or _is_track(item.name, sheets):
                continue
            info = infos[folder].get(item.name) or by_rom[folder].get(item.name.casefold())
            if info is not None and (info["kind"] != "game" or (info.get("name") or "").startswith(NO_GAME)):
                continue
            rom = info["rom"] if info is not None else item.name
            info = _with_twins(info, folder, item.name, heirs, by_rom)
            info = _with_parts(info, [_with_twins(by_rom[folder].get(name.casefold()), folder, name, heirs, by_rom)
                                      for name in parts.get(item.name, ())])
            if doubts is not None:
                info = doubts.of(info, folder)
            gaps = missing(info, plan.wanted)
            if not gaps:
                continue
            members_of = [(member.name, member.sha256) for member in item.members] if item.members else None
            sha256 = item.sha256 or store.file_checksum(folder, item.name, item.size, item.mtime_ns)
            job = Job(folder, rom, item.name, path, system, arcade, members_of, sha256, (item.size, item.mtime_ns),
                      info, gaps, 1, _ANSWER_TIME, _order(item.name, config))
            answer = kept(store, path, system, arcade, members_of, sha256, now)
            media = [gap for gap in gaps if gap in MEDIA]
            if answer is not None:
                if answer.no_game:
                    media = []
                    if "name" in ((info or {}).get("edited") or ()):
                        continue
                else:
                    gift = translate(answer.data, gaps, plan.languages, region_codes(item.name, config))
                    if answer.game is None or not (gift.values or gift.media):
                        plan.known_gaps += 1
                        continue
                    media = list(gift.media)
                job.requests = job.seconds = 0
            job.requests += len(media)
            job.seconds += sum(_MEDIUM_TIME[name] for name in media)
            plan.jobs.append(job)


class _Doubts:
    """The box art and logos of a platform that show something else (workbench_picture). The user's files stay as
    they are: such a medium only counts as missing."""

    def __init__(self, plan: ScrapePlan, collection, members: list[str], infos: dict, kept_files: set):
        from workbench_db import folder_path
        from workbench_picture import RIGHT, Judge

        self.judge, self.wanted = Judge(collection._db), [name for name in RIGHT if name in plan.wanted]
        self.folders = {folder: folder_path(plan.root, folder) for folder in members}
        self.fetched = media_folder(collection).as_posix().casefold() + "/"
        # all at once, several at a time; what other versions hand over is looked at when its game comes
        places = [place for folder in members for rom, info in infos[folder].items()
                  if _path_key(self.folders[folder] / rom) in kept_files
                  for _name, path in self._shown(info) if (place := self._place(folder, path)) is not None]
        self.judge.look(places, lambda number, count: plan.looking(members[0], number, count))

    def _shown(self, info: dict | None):
        """(category, the path of the picture shown for it), without those that came from ScreenScraper."""
        from workbench_gamelist import is_box_art

        media = (info or {}).get("media") or {}
        for name in self.wanted:
            path = next((path for category in CATEGORIES[name] for path in media.get(category, ())), None)
            if path is None and name == "boxart":
                path = next(filter(is_box_art, media.get("image", ())), None)
            if path is not None and not path.casefold().startswith(self.fetched):
                yield name, path

    def _place(self, folder: str, path: str) -> Path | None:
        """The file: in the game's folder or, handed over by another version, in that one's."""
        folders = [self.folders[folder], *(place for name, place in self.folders.items() if name != folder)]
        return next((place for base in folders if (place := base / path).is_file()), None)

    def of(self, info: dict | None, folder: str) -> dict | None:
        """The game's information, with "doubted": category -> the path of the picture that is something else."""
        from workbench_picture import is_right

        doubted = {}
        for name, path in self._shown(info):
            place = self._place(folder, path)
            if place is not None and not is_right(self.judge.look([place])[place], name):
                doubted[name] = path
        return dict(info, doubted=doubted) if doubted else info


_SHEETS = {".cue", ".ccd", ".gdi"}  # the game of a disc image; its tracks are files beside it
_TRACKS = {".bin", ".img", ".sub", ".wav", ".raw", ".iso"}


def _is_track(name: str, sheets: list[str]) -> bool:
    path = PurePosixPath(name)
    return path.suffix.casefold() in _TRACKS and any(str(path.with_suffix("")).casefold().startswith(sheet)
                                                     for sheet in sheets)


def _path_key(path: Path) -> str:
    return os.path.normcase(str(path))


def _with_twins(info: dict | None, folder: str, name: str, heirs: dict, by_rom: dict) -> dict | None:
    """What the golden copy will know of a kept file: its versions that go hand over their media, and the same
    file in another folder its information (workbench_golden._information_jobs)."""
    from workbench_golden import _fill_from_twin, _other_collection

    marked_files = heirs.get((folder, name.casefold()))
    if not marked_files:
        return info
    known = dict(info or {"kind": "game", "created": True})
    known["media"] = dict(known.get("media") or {})
    for other, marked in marked_files:
        twin = by_rom.get(other, {}).get(marked)
        if twin is None:
            continue
        for category, paths in (twin.get("media") or {}).items():
            known["media"].setdefault(category, paths)
        if other != folder and (PurePosixPath(marked).name == PurePosixPath(name).name.casefold()
                                or _other_collection(other, folder)):
            _fill_from_twin(known, twin, _other_collection(other, folder))
    return known


def _with_parts(info: dict | None, parts: list) -> dict | None:
    """With what the entries of its discs and tracks know, as the golden copy writes it."""
    from workbench_golden import _fill_from_twin

    for part in parts:
        if part is None or part["kind"] != "game":
            continue
        info = dict(info or {"kind": "game", "created": True})
        info["media"] = dict(info.get("media") or {})
        _fill_from_twin(info, part)
        for category, paths in (part.get("media") or {}).items():
            info["media"].setdefault(category, paths)
    return info


def _order(name: str, config) -> tuple:
    """Games with a region first, hacks and translations last: unknown files have a smaller limit of their own."""
    tags = [tag for group in parse_tag_groups(PurePosixPath(name).name)[1] for tag in group]
    hack = any(_HACK.fullmatch(tag.strip()) for tag in tags)
    return hack, not any(config.is_region(config.canonical(tag)) for tag in tags)


# The run ----------------------------------------------------------------------------------------------

NO_GAME = "ZZZ(notgame)"  # how Skraper names a file that is no game; such files leave the golden copy
_TRIES = 3  # so many games in a row with an error of their own, then the run ends
_SHOWN = 200  # names per list of the report


@dataclass
class ScrapeOutcome:
    filled: list = field(default_factory=list)  # (folder, rom) with new information or media
    media: Counter = field(default_factory=Counter)
    unknown: list = field(default_factory=list)
    no_games: list = field(default_factory=list)
    failed: list = field(default_factory=list)
    nothing_new: int = 0  # known there, but without what was missing
    remaining: int = 0
    stopped: bool = False  # by the user
    error: str | None = None  # the kind of ScreenScraperError that ended the run
    disk_error: str | None = None
    limits: Limits | None = None

    @property
    def changed(self) -> bool:
        return bool(self.filled or self.no_games)

    def message(self) -> str:
        lines = []
        if self.error is not None:
            lines += [error_text(self.error), ""]
        if self.disk_error is not None:
            lines += [tr("scrape.disk_error", error=self.disk_error), ""]
        lines.append(tr("scrape.report.filled", count=_number(len(self.filled))))
        if self.media:
            lines.append(tr("scrape.report.media", media=", ".join(
                f"{shown_name(name)} {_number(self.media[name])}" for name in MEDIA if self.media[name])))
        if self.nothing_new:
            lines.append(tr("scrape.report.nothing_new", count=_number(self.nothing_new)))
        if self.remaining:
            lines.append(tr("scrape.report.remaining", count=_number(self.remaining)))
        if self.limits is not None and self.limits.per_day is not None:
            lines.append(tr("scrape.free", free=_number(free_today(self.limits)), limit=_number(self.limits.per_day)))
        if self.changed:
            lines += ["", tr("scrape.report.next")]
        for key, games in (("no_games", self.no_games), ("unknown", self.unknown), ("failed", self.failed)):
            if games:
                lines += ["", tr(f"scrape.report.{key}", count=_number(len(games)))]
                lines += [f"  {_shown(folder)}: {rom}" for folder, rom in games[:_SHOWN]]
                if len(games) > _SHOWN:
                    lines.append("  " + tr("scrape.report.more", count=_number(len(games) - _SHOWN)))
        return "\n".join(lines)


def error_text(kind: str) -> str:
    return tr(f"scrape.error.{kind}")


def run_scrape(plan: ScrapePlan, client: Client, config, progress=None, stop=None) -> ScrapeOutcome:
    """Asks for the games of the plan and fills them, as many at the same time as the account may ask for; each is
    written at once and completely, so that an interrupted run loses nothing. Only the database and the game
    repository's donor media change. progress(text, done, total)."""
    run = _Run(plan, client, config, progress, stop)
    others = [threading.Thread(target=run.work, daemon=True)
              for _number in range(min(client.limits.at_once, len(plan.jobs)) - 1)]
    for thread in others:
        thread.start()
    run.work()
    for thread in others:
        thread.join()
    if run.failure is not None:
        raise run.failure
    run.outcome.remaining = len(plan.jobs) - run.done
    return run.outcome


class _Run:
    """The state several threads share: each takes the next game until there is none or something ends the run."""

    def __init__(self, plan: ScrapePlan, client: Client, config, progress, stop):
        from workbench_golden import TimeLeft

        self.plan, self.client, self.config, self.progress, self.stop = plan, client, config, progress, stop
        self.outcome = ScrapeOutcome(limits=client.limits)
        self.left = TimeLeft(sum(job.seconds for job in plan.jobs))
        self.jobs = iter(plan.jobs)
        self.started = self.done = self.in_a_row = 0
        self.ended = False
        self.failure: BaseException | None = None  # what no thread expected: raised by run_scrape
        self.lock = threading.Lock()

    def work(self) -> None:
        from workbench_db import Collection

        try:
            with Collection(self.plan.root) as collection:  # each thread its own connection to the database
                collection._db.execute("PRAGMA busy_timeout = 60000")  # another thread writes just now
                store = AnswerStore(collection)
                configs: dict = {}
                while (job := self._next()) is not None:
                    if job.folder not in configs:
                        configs[job.folder] = _own_config(collection, job.folder, self.config)
                    if not self._fill(job, collection, store, configs[job.folder]):
                        return
        except BaseException as error:
            with self.lock:
                self.ended = True
                self.failure = self.failure or error

    def _next(self) -> Job | None:
        with self.lock:
            if self.stop is not None and self.stop.is_set() and not self.ended:
                self.outcome.stopped = self.ended = True
            job = None if self.ended else next(self.jobs, None)
            if job is None:
                return None
            self.started += 1
            if self.progress:
                total = len(self.plan.jobs)
                self.progress(tr("scrape.running", platform=_shown(job.folder), game=PurePosixPath(job.rom).name,
                                 number=_number(self.started), count=_number(total), left=self.left.text(),
                                 today=_used_today(self.client.limits)),
                              self.done, total)
            return job

    def _fill(self, job: Job, collection, store: AnswerStore, config) -> bool:
        """One game; False: the run ends. The games other threads have begun are still completed."""
        try:
            report = _one_game(self.plan, job, self.client, collection, store, config)
        except Stopped:
            with self.lock:
                self.outcome.stopped = self.ended = True
            return False
        except ScreenScraperError as error:
            goes_on = _only_this_game(error, self.client)
            with self.lock:
                self.in_a_row += 1
                if self.in_a_row >= _TRIES or not goes_on:
                    self.outcome.error, self.ended = self.outcome.error or error.kind, True
                    return False
                self.outcome.failed.append((job.folder, job.rom))
        except OSError as error:  # our disk is full, or the network drive is gone
            with self.lock:
                self.outcome.disk_error, self.ended = error.strerror or type(error).__name__, True
            return False
        else:
            with self.lock:
                self.in_a_row = 0
                report(self.outcome)
        with self.lock:
            self.done += 1
            self.left.add(job.seconds)
        return True


def _own_config(collection, folder: str, config):
    from workbench_db import with_own_settings

    return with_own_settings(config, collection.own_config(collection.members(folder)[0]))


def _only_this_game(error: ScreenScraperError, client: Client) -> bool:
    """Whether the run can go on: an odd answer about one game, or one the server takes too long for while it
    still answers otherwise (seen with files that are no game)."""
    if error.kind in (BAD_ANSWER, BAD_REQUEST):
        return True
    if error.kind != OFFLINE:
        return False
    try:
        client.account()
    except (ScreenScraperError, Stopped):
        return False
    return True


def _one_game(plan: ScrapePlan, job: Job, client: Client, collection, store: AnswerStore, config):
    """Asks for a game and fills it; returns what notes the result in the outcome."""
    game = (job.folder, job.rom)

    def remember(sha256: str) -> None:
        store.save_file_checksum(job.folder, job.file, *job.stamp, sha256)

    def nothing_new(outcome: ScrapeOutcome) -> None:
        outcome.nothing_new += 1

    answer = find(client, store, job.path, job.system, job.arcade, job.members, job.sha256, on_checksum=remember)
    if answer is None:
        return lambda outcome: outcome.failed.append(game)  # the file cannot be read
    if answer.no_game:
        marked = _mark_no_game(collection, job, answer)
        return (lambda outcome: outcome.no_games.append(game)) if marked else nothing_new
    if answer.game is None:
        return lambda outcome: outcome.unknown.append(game)
    gift = fill(client, collection, job.folder, job.rom, answer, job.system, config, plan.languages, plan.wanted, job.info)
    if not gift.values and not gift.media:
        return nothing_new

    def filled(outcome: ScrapeOutcome) -> None:
        outcome.filled.append(game)
        outcome.media.update(name for name in gift.media if name != "image" or "image" in plan.wanted)

    return filled


def _mark_no_game(collection, job: Job, answer: Answer) -> bool:
    """Names the file as Skraper does, so that the rules drop it ("Not a game according to the scraper") until k
    brings it back; the old name is kept, and discarding what came from ScreenScraper restores it."""
    info = job.info or {}
    if "name" in (info.get("edited") or ()):
        return False
    names = [str(entry.get("text") or "") for entry in answer.data.get("noms") or [] if isinstance(entry, dict)]
    name = next((name for name in names if name), "")
    if not name.startswith(NO_GAME):
        name = f"{NO_GAME}:{name}"
    before = {"name": info["name"]} if info.get("name") and not info.get("created") else None
    with collection._db:
        collection.enrich(job.folder, job.rom, {"name": name}, None, [], f"{SOURCE}/{job.system}/{answer.game}", DONOR,
                          before)
    return True


# One game, searched by its name ------------------------------------------------------------------------

@dataclass
class OneGame:
    """A game the user looks for by name, because its file is not known there or was taken for another game."""

    root: Path
    folder: str
    rom: str
    system: int | None  # None: ScreenScraper has no such system
    info: dict | None  # as the database has it
    own: dict | None  # the same without what came from ScreenScraper
    taken: set  # the games there it has something from, (system, game)
    wanted: frozenset
    languages: list
    config: object

    def base(self, game: int) -> dict | None:
        """What counts as there already if this game is picked: another one replaces what came before."""
        return self.info if self.taken <= {(self.system, game)} else self.own

    @property
    def gaps(self) -> list[str]:
        return missing(self.own, self.wanted)


@dataclass
class Hit:
    """A game of ScreenScraper's answer to a name."""

    game: int
    name: str
    year: str
    publisher: str
    players: str
    data: dict
    gift: Gift  # what it would fill
    replaces: bool  # what the game already has from ScreenScraper goes
    about: str = ""  # its description, to recognise it


def one_game(root: Path, folder: str, rom: str, wanted, languages: list[str], config) -> OneGame:
    from workbench_db import Collection

    with Collection(root) as collection:
        known = collection.game_info(folder)
        info = known.get(rom) or next((values for name, values in known.items() if name.casefold() == rom.casefold()),
                                      None)
        system = system_number(folder, collection.assigned_system(folder))
        own, taken = _without_screenscraper(info, media_folder(collection))
        own_config = _own_config(collection, folder, config)
    return OneGame(Path(root), folder, info["rom"] if info else rom, system, info, own, taken, frozenset(wanted),
                   languages, own_config)


def _without_screenscraper(info: dict | None, place: Path) -> tuple[dict | None, set]:
    """(a game's information as if it had never got anything from there, the games it got something from)."""
    if info is None:
        return None, set()
    own, taken = dict(info, media={}), set()
    for column, source in info["donor"].items():
        found = re.fullmatch(rf"{SOURCE}/(\d+)/(\d+)", str(source))
        if found:
            taken.add((int(found[1]), int(found[2])))
            if column not in info["edited"]:
                own[column] = info["before"].get(column)
    start = place.as_posix().casefold() + "/"
    for category, paths in info["media"].items():
        for path in paths:
            if path.casefold().startswith(start):
                found = re.match(r"(\d+)/(\d+)-", path[len(start):])
                if found:
                    taken.add((int(found[1]), int(found[2])))
            else:
                own["media"].setdefault(category, []).append(path)
    return own, taken


_LIST_NUMBER = re.compile(r"^(?:0\d+|\d{3})\.?[\s_-]+")


def search_text(one: OneGame) -> str:
    """What to search for first: the file's title, without a list number ("011 Mario Bros")."""
    from workbench_gamelist import title_of

    title = title_of(one.rom)
    return title if is_arcade_folder(one.folder) else _LIST_NUMBER.sub("", title).strip() or title


def search_games(client: Client, one: OneGame, text: str) -> list[Hit]:
    """The games of the system whose name fits, the likeliest first; one request. Files that are no game, which
    ScreenScraper lists too, are left out."""
    from workbench_view import players_text

    hits = []
    regions = region_codes(PurePosixPath(one.rom).name, one.config)
    for data in client.search(text.strip(), one.system):
        names = {entry.get("region"): str(entry["text"]) for entry in data.get("noms") or []
                 if isinstance(entry, dict) and entry.get("text")}
        name = next((names[region] for region in [*regions, "ss"] if region in names), next(iter(names.values()), ""))
        if str(data.get("notgame")).casefold() == "true" or not name or name.startswith(NO_GAME):
            continue
        game = int(data["id"])
        facts = translate(data, list(FIELDS), one.languages, regions).values
        base = one.base(game)
        hits.append(Hit(game, html.unescape(name), (facts.get("release_date") or "")[:4], facts.get("publisher") or "",
                        players_text(facts.get("players")), data,
                        translate(data, missing(base, one.wanted), one.languages, regions), base is not one.info,
                        facts.get("description") or ""))
    return hits


def take_hit(client: Client, one: OneGame, hit: Hit) -> Gift:
    """Fills the game from the one picked; what it had from another game there goes. The choice is kept as the
    answer for the file, so that a later run does not ask again."""
    from workbench_db import Collection

    with Collection(one.root) as collection:
        answer = Answer(hit.game, {key: value for key, value in hit.data.items() if key not in ("roms", "notgame")},
                        True, datetime.now())

        def forget() -> None:
            if hit.replaces:
                collection.discard_enrichment(SOURCE, str(media_folder(collection)), (one.folder, one.rom))

        gift = fill(client, collection, one.folder, one.rom, answer, one.system, one.config, one.languages, one.wanted,
                    one.base(hit.game), forget)
        if gift.values or gift.media:
            _keep_choice(collection, one, answer)
    return gift


def _keep_choice(collection, one: OneGame, answer: Answer) -> None:
    """Only with a checksum that is known already: reading a large file would take long."""
    store = AnswerStore(collection)
    item = next((item for item in collection.load_facts(one.folder) or []
                 if item.name.casefold() == one.rom.casefold()), None)
    if item is None:
        return
    single = len(item.members or ()) == 1 and not is_arcade_folder(one.folder)
    sha256 = item.members[0].sha256 if single else None
    sha256 = sha256 or item.sha256 or store.file_checksum(one.folder, item.name, item.size, item.mtime_ns)
    if sha256:
        store.save_answer(sha256, one.system, answer)


# Taking everything back ---------------------------------------------------------------------------------

def scraped_games(root: Path) -> list[tuple[str, str]]:
    """The games, (folder, rom), that have something from ScreenScraper."""
    from workbench_db import Collection

    with Collection(root) as collection:
        return collection.donor_games(SOURCE, str(media_folder(collection)))


def discard_scraped(root: Path) -> None:
    """Takes back all information and media from ScreenScraper, also "no game". The answers stay: filling the gaps
    again only loads the media anew."""
    from workbench_db import Collection

    with Collection(root) as collection:
        place = media_folder(collection)
        collection.discard_enrichment(SOURCE, str(place))
    for folder in [*(place.iterdir() if place.is_dir() else ()), place]:
        try:
            folder.rmdir()  # only an empty one
        except OSError:
            pass
