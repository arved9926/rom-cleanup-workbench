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

"""Asking ScreenScraper.fr for a game (Merkliste 163, docs/screenscraper-plan.md).

The only module that goes to the internet, and only when called: nothing in the program calls it yet (the
button comes in a later step). It knows how to ask, how fast and how often, and what an error means; what the
fields of an answer mean to our database is the matter of workbench_scrape.

ScreenScraper wants every credential in the address of the request. So no address ever appears in an error
here, and answers are kept without them (their media addresses repeat the credentials).

Every answer is kept in the game repository's database, "not known" too: ScreenScraper counts the requests
of a day, and those for unknown files once more on their own.
"""
from __future__ import annotations

import hashlib
import http.client
import json
import os
import re
import ssl
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
import zlib
from collections import deque
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

from rom_cleanup_workbench import _CHUNK_SIZE, _ZIP_DEFECT_ERRORS, _ZIP_READ_ERRORS

API_URL = "https://api.screenscraper.fr/api2/"
SOFTNAME = "RomCleanupWorkbench"
TIMEOUT = 150  # seconds; an answer about a file that is no game took 70 (it lists thousands of files)
MAX_ANSWER = 32 * 1024 * 1024  # bytes; more is no answer about a game
AT_ONCE = 4  # requests at the same time at most, also where an account may send more
COUNT_LAG = 50  # requests; the server's count of today runs behind by tens (seen 2026-12-18)
CERTIFICATES = (  # the system's certificates: Debian and Arch, Fedora, openSUSE, Alpine
    "/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt",
    "/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem", "/etc/ssl/ca-bundle.pem", "/etc/ssl/cert.pem")
UNKNOWN_DAYS = 90  # so long a file ScreenScraper does not know is not asked for again

# What went wrong. All but NOT_FOUND end a run; nothing but NOT_FOUND may be kept as an answer.
NOT_FOUND = "not_found"
TOO_FAST = "too_fast"  # still after slowing down
DAY_USED = "day_used"  # the requests of today are used up
UNKNOWN_USED = "unknown_used"  # too many unknown files today
BUSY = "busy"  # closed for non-members and inactive members: the server is overloaded
DEVELOPER = "developer"  # the program's own credentials are refused
LOGIN = "login"  # the user's name or password is wrong (the name, not the e-mail address)
CLOSED = "closed"  # the API is closed altogether
BLOCKED = "blocked"  # this version of the program is refused: never try again with it
BAD_REQUEST = "bad_request"  # our mistake
OFFLINE = "offline"  # no connection, or the server failed
BAD_ANSWER = "bad_answer"  # something came that is no answer of the API

_KINDS = {400: BAD_REQUEST, 401: BUSY, 403: DEVELOPER, 423: CLOSED, 426: BLOCKED, 429: TOO_FAST, 430: DAY_USED,
          431: UNKNOWN_USED}
_FINAL = (DEVELOPER, LOGIN, BLOCKED)  # asking again cannot help: the client refuses every further request
_WAITS = {TOO_FAST: (5, 15, 30, 60), OFFLINE: (5,)}  # seconds before each new try
# How a medium begins -> its file's suffix. Anything else is no medium: errors come as text with status 200.
_MEDIA = ((b"\x89PNG\r\n\x1a\n", ".png"), (b"\xff\xd8\xff", ".jpg"), (b"GIF8", ".gif"), (b"%PDF-", ".pdf"))
_MEDIA_PAGES = ("mediaJeu.php", "mediaVideoJeu.php", "mediaManuelJeu.php")
MAX_MEDIUM = 512 * 1024 * 1024  # bytes
_CREDENTIALS = re.compile(r"\b(?:devid|devpassword|softname|ssid|sspassword)=[^&#\s\"'<>]*(?:&(?:amp;)?)?")


class ScreenScraperError(Exception):
    """A request without an answer. kind is one of the constants above; never holds an address."""

    def __init__(self, kind: str, status: int | None = None):
        super().__init__(kind if status is None else f"{kind} ({status})")
        self.kind = kind
        self.status = status


class Stopped(Exception):
    """The user stopped the run while it waited."""


class _DiskError(Exception):
    """Writing a medium failed here; carries the OSError past the handling of network errors."""


@dataclass(frozen=True)
class Login:
    """A name and a password, the program's (devid) or the user's (ssid); neither shows the password."""

    name: str
    password: str = field(repr=False)


@dataclass(frozen=True)
class Checksums:
    """What ScreenScraper knows a file by; crc, md5 and sha1 in lower case."""

    sha256: str
    crc: str
    md5: str
    sha1: str
    size: int


def checksums_of(path: Path, member: str | None = None) -> Checksums | None:
    """The checksums of a file, or of one file inside a ZIP; None if it cannot be read. Reads it once."""
    try:
        if member is None:
            with open(path, "rb") as handle:
                return _read_checksums(handle)
        with zipfile.ZipFile(path) as archive, archive.open(member) as handle:
            return _read_checksums(handle)
    except (OSError, KeyError, *_ZIP_DEFECT_ERRORS, *_ZIP_READ_ERRORS):
        return None


def _read_checksums(handle) -> Checksums:
    sha256, md5, sha1 = hashlib.sha256(), hashlib.md5(usedforsecurity=False), hashlib.sha1(usedforsecurity=False)
    crc = size = 0
    while chunk := handle.read(_CHUNK_SIZE):
        for digest in (sha256, md5, sha1):
            digest.update(chunk)
        crc = zlib.crc32(chunk, crc)
        size += len(chunk)
    return Checksums(sha256.hexdigest(), f"{crc:08x}", md5.hexdigest(), sha1.hexdigest(), size)


@dataclass
class Limits:
    """What the account may ask for and has asked for today; None: not told yet."""

    threads: int | None = None
    per_minute: int | None = None
    per_day: int | None = None
    unknown_per_day: int | None = None
    today: int = 0
    unknown_today: int = 0

    def read(self, user: dict) -> None:
        """Takes over the block ssuser, which comes with every answer. A missing or odd value changes nothing."""
        for attribute, names in (
                ("threads", ("maxthreads",)),
                ("per_minute", ("maxrequestspermin", "maxrequestsperdmin")),  # the description has both spellings
                ("per_day", ("maxrequestsperday",)), ("unknown_per_day", ("maxrequestskoperday",)),
                ("today", ("requeststoday",)), ("unknown_today", ("requestskotoday",))):
            for name in names:
                try:
                    value = int(user[name])
                except (KeyError, TypeError, ValueError):
                    continue
                if value < 0:
                    continue
                counted = getattr(self, attribute)
                if not (attribute.endswith("today") and 0 < counted - value <= COUNT_LAG):  # far lower: a new day
                    setattr(self, attribute, value)
                break

    @property
    def at_once(self) -> int:
        """How many requests may be under way at the same time; one until the account told more."""
        return min(max(1, self.threads or 1), AT_ONCE)

    def used_up(self) -> str | None:
        """DAY_USED, UNKNOWN_USED or None."""
        if self.per_day is not None and self.today >= self.per_day:
            return DAY_USED
        if self.unknown_per_day is not None and self.unknown_today >= self.unknown_per_day:
            return UNKNOWN_USED
        return None


def secure_context() -> ssl.SSLContext:
    """Checks the server's certificate, always. The Linux package is built on Ubuntu, and its OpenSSL looks for the
    system's certificates only where Ubuntu has them; other distributions keep them elsewhere."""
    context = ssl.create_default_context()
    found = ssl.get_default_verify_paths()
    if sys.platform != "win32" and found.cafile is None and found.capath is None:
        bundle = next((name for name in CERTIFICATES if Path(name).is_file()), None)
        if bundle is not None:
            context.load_verify_locations(bundle)
    return context


class _SameHost(urllib.request.HTTPRedirectHandler):
    """The address holds passwords: a redirect may lead neither to another server nor away from https."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        old, new = urllib.parse.urlsplit(req.full_url), urllib.parse.urlsplit(newurl)
        if (old.scheme, old.netloc) != (new.scheme, new.netloc):
            raise ScreenScraperError(BAD_ANSWER, code)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class Client:
    """Asks ScreenScraper and keeps to the limits of the account: so many requests at the same time (from several
    threads), in a minute and on a day.

    stop: set by the user's stop button; a wait then ends at once with Stopped. clock and wait are for the
    tests; wait(seconds) returns True if stopped.
    """

    def __init__(self, developer: Login, user: Login, url: str = API_URL, stop: threading.Event | None = None,
                 clock=time.monotonic, wait=None, timeout: float = TIMEOUT):
        parts = urllib.parse.urlsplit(url)
        if parts.scheme != "https" and parts.hostname != "127.0.0.1":  # the tests' own server
            raise ValueError("ScreenScraper is only asked over https")
        self.limits = Limits()
        self._developer, self._user, self._url = developer, user, url
        self._stop = stop or threading.Event()
        self._clock, self._wait = clock, wait or self._stop.wait
        self._timeout = timeout
        self._sent: deque[float] = deque()  # when the requests of the last minute went out
        self._final: ScreenScraperError | None = None
        self._lock = threading.RLock()  # the pace, the limits and _final; never held while a request is under way
        self._slots = threading.Condition()
        self._under_way = 0
        self._alone: dict = {}  # what is being asked or loaded -> [its lock, how many threads want it]
        self._opener = urllib.request.build_opener(_SameHost, urllib.request.HTTPSHandler(context=secure_context()))

    @property
    def stopped(self) -> bool:
        return self._stop.is_set()

    def account(self) -> Limits:
        """Checks the credentials and asks what the account may do (ssuserInfos)."""
        self._ask("ssuserInfos.php", {})
        return self.limits

    @contextmanager
    def alone(self, what):
        """Only one thread at a time for the same thing (a content, a medium): the next one finds it done."""
        with self._lock:
            entry = self._alone.setdefault(what, [threading.Lock(), 0])
            entry[1] += 1
        try:
            with entry[0]:
                yield
        finally:
            with self._lock:
                entry[1] -= 1
                if not entry[1]:
                    del self._alone[what]

    def find_game(self, checksums: Checksums, system: int, file_name: str, rom_type: str = "rom") -> dict:
        """The game of a file (jeuInfos, block "jeu"), without credentials; ScreenScraperError NOT_FOUND if unknown.

        file_name: with its extension; a path before it is cut off, the API refuses one."""
        answer = self._ask_for_game("jeuInfos.php", {
            "crc": checksums.crc, "md5": checksums.md5, "sha1": checksums.sha1, "romtaille": checksums.size,
            "systemeid": system, "romtype": rom_type, "romnom": re.split(r"[\\/]", file_name)[-1]})
        game = answer.get("jeu")
        if not isinstance(game, dict) or _number(game.get("id")) is None:
            raise ScreenScraperError(BAD_ANSWER)
        return without_credentials(game)

    def search(self, name: str, system: int) -> list[dict]:
        """Up to 30 games by name, the likeliest first (jeuRecherche); [] if there is none."""
        try:
            answer = self._ask_for_game("jeuRecherche.php", {"recherche": name, "systemeid": system})
        except ScreenScraperError as error:
            if error.kind == NOT_FOUND:
                return []
            raise
        games = answer.get("jeux")
        if not isinstance(games, list):
            raise ScreenScraperError(BAD_ANSWER)
        # without a hit the list may hold one empty entry
        return [without_credentials(game) for game in games
                if isinstance(game, dict) and _number(game.get("id")) is not None]

    def medium(self, address: str, target: Path) -> Path | None:
        """Loads a medium of an answer (its "url") to target, plus the suffix of what came; None if there is none.

        Of the address only the page and the medium's own parameters count: the credentials go to our server
        alone. The file appears under its name only when it is complete."""
        parts = urllib.parse.urlsplit(address)
        page = parts.path.rsplit("/", 1)[-1]
        given = dict(urllib.parse.parse_qsl(parts.query))
        values = {key: given[key] for key in ("systemeid", "jeuid", "media") if key in given}
        if page not in _MEDIA_PAGES or len(values) != 3:
            return None
        target.parent.mkdir(parents=True, exist_ok=True)
        partial = target.with_name(target.name + ".part")
        try:
            self._check_day(unknown=False)
            try:
                start = self._ask(page, values, lambda reply: self._save(reply, partial))
            except ScreenScraperError as error:
                if error.kind == NOT_FOUND:
                    return None
                raise
            suffix = next((suffix for magic, suffix in _MEDIA if start.startswith(magic)),
                          ".mp4" if start[4:8] == b"ftyp" else None)
            if suffix is None:
                if start.strip() == b"NOMEDIA":
                    return None
                raise ScreenScraperError(BAD_ANSWER)
            final = target.with_name(target.name + suffix)
            os.replace(partial, final)
            return final
        finally:
            partial.unlink(missing_ok=True)

    def _save(self, reply, partial: Path) -> bytes:
        """Writes a reply to a file; its first bytes. A connection that ends early is an error."""
        start, size = b"", 0
        try:
            handle = open(partial, "wb")
        except OSError as error:  # our disk, not the network
            raise _DiskError() from error
        with handle:
            while chunk := reply.read(64 * 1024):
                if self._stop.is_set():
                    raise Stopped()
                start = start or chunk[:16]
                size += len(chunk)
                if size > MAX_MEDIUM:
                    raise ScreenScraperError(BAD_ANSWER)
                try:
                    handle.write(chunk)
                except OSError as error:
                    raise _DiskError() from error
        expected = reply.headers.get("Content-Length")
        if expected and expected.isdigit() and int(expected) != size:
            raise ScreenScraperError(OFFLINE)
        return start

    def _check_day(self, unknown: bool = True) -> None:
        """Asks nothing more once the day is used up; unknown: whether the limit of unknown files counts too."""
        def used_up():
            kind = self.limits.used_up()
            return kind if unknown or kind == DAY_USED else None

        if used_up():  # by our own count; it may be a new day: the server knows
            self.account()
            if kind := used_up():
                raise ScreenScraperError(kind)

    def _ask_for_game(self, page: str, values: dict) -> dict:
        self._check_day()
        return self._ask(page, values)

    def _ask(self, page: str, values: dict, read=None):
        """The block "response" of an answer, or what read makes of the reply. Waits and tries again where that
        can help."""
        tries: dict[str, int] = {}
        while True:
            with self._slot():
                with self._lock:
                    if self._final:
                        raise ScreenScraperError(self._final.kind, self._final.status)
                    self._keep_pace()
                    self.limits.today += 1
                try:
                    return self._send(page, values, read or self._read_answer)
                except ScreenScraperError as error:
                    kind = error.kind
                    if kind in _FINAL:
                        self._final = error
                    waits = _WAITS.get(kind, ())
                    done = tries.get(kind, 0)
                    if done >= len(waits):
                        raise
            tries[kind] = done + 1
            if kind == TOO_FAST:
                with self._lock:  # nobody else asks meanwhile
                    self._pause(waits[done])
            else:
                self._pause(waits[done])

    @contextmanager
    def _slot(self):
        """Waits until another request may be under way."""
        with self._slots:
            while self._under_way >= self.limits.at_once:
                if self._stop.is_set():
                    raise Stopped()
                self._slots.wait(0.5)
            self._under_way += 1
        try:
            yield
        finally:
            with self._slots:
                self._under_way -= 1
                self._slots.notify()

    def _pause(self, seconds: float) -> None:
        if self._wait(seconds) or self._stop.is_set():
            raise Stopped()

    def _keep_pace(self) -> None:
        """Waits until another request fits into the minute; before the limits are known, one a second."""
        if self._stop.is_set():
            raise Stopped()
        now = self._clock()
        while self._sent and now - self._sent[0] >= 60:
            self._sent.popleft()
        delay = 0.0
        if self.limits.per_minute is None:
            if self._sent:
                delay = self._sent[-1] + 1 - now
        elif len(self._sent) >= max(1, self.limits.per_minute):
            delay = self._sent[-max(1, self.limits.per_minute)] + 60 - now
        if delay > 0:
            self._pause(delay)
        self._sent.append(self._clock())

    def _send(self, page: str, values: dict, read):
        query = urllib.parse.urlencode({
            "devid": self._developer.name, "devpassword": self._developer.password, "softname": SOFTNAME,
            "ssid": self._user.name, "sspassword": self._user.password, "output": "json", **values})
        request = urllib.request.Request(f"{self._url}{page}?{query}", headers={"User-Agent": SOFTNAME})
        # "from None" and no text of the original error: it may name the address with the passwords
        try:
            with self._opener.open(request, timeout=self._timeout) as reply:
                return read(reply)
        except _DiskError as error:
            raise error.__cause__ from None
        except urllib.error.HTTPError as error:
            raise self._refused(error) from None
        except (OSError, http.client.HTTPException, ValueError):
            raise ScreenScraperError(OFFLINE) from None

    def _read_answer(self, reply) -> dict:
        data = reply.read(MAX_ANSWER + 1)
        if len(data) > MAX_ANSWER:
            raise ScreenScraperError(BAD_ANSWER)
        try:
            response = json.loads(data.decode("utf-8", "replace"), strict=False)["response"]
        except (ValueError, KeyError, TypeError, RecursionError):
            raise ScreenScraperError(BAD_ANSWER) from None
        if not isinstance(response, dict):
            raise ScreenScraperError(BAD_ANSWER)
        if isinstance(user := response.get("ssuser"), dict):
            with self._lock:
                self.limits.read(user)
        return response

    def _refused(self, error: urllib.error.HTTPError) -> ScreenScraperError:
        """What a status means. A 404 counts as "not known" only in ScreenScraper's own words ("non trouvée"):
        any other page that is missing would be kept as an answer for months. A 403 is about the program's
        credentials or the user's ("identifiants utilisateurs"); only the words tell."""
        with error:
            try:
                text = error.read(4096).lower() if error.code in (403, 404) else b""
            except (OSError, http.client.HTTPException):
                text = b""
            if error.code == 403 and b"utilisateur" in text:
                return ScreenScraperError(LOGIN, 403)
            if error.code == 404:
                if b"trouv" not in text:
                    return ScreenScraperError(BAD_ANSWER, 404)
                with self._lock:
                    self.limits.unknown_today += 1
                return ScreenScraperError(NOT_FOUND, 404)
        if error.code >= 500:
            return ScreenScraperError(OFFLINE, error.code)
        return ScreenScraperError(_KINDS.get(error.code, BAD_ANSWER), error.code)


def without_credentials(value):
    """An answer without the credentials its media addresses repeat."""
    if isinstance(value, str):
        return _CREDENTIALS.sub("", value)
    if isinstance(value, list):
        return [without_credentials(item) for item in value]
    if isinstance(value, dict):
        return {key: without_credentials(item) for key, item in value.items()}
    return value


def _number(value) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def same_content(game: dict, checksums: Checksums) -> bool:
    """Whether ScreenScraper lists this very content for the game; otherwise it went by the file name."""
    roms = game.get("roms")
    for rom in [game.get("rom"), *(roms if isinstance(roms, list) else [])]:
        if isinstance(rom, dict) and any(
                str(rom.get(key) or "").casefold() == own
                for key, own in (("romsha1", checksums.sha1), ("rommd5", checksums.md5), ("romcrc", checksums.crc))):
            return True
    return False


@dataclass
class Answer:
    """What ScreenScraper said about a content on a system. game is None: not known there."""

    game: int | None
    data: dict  # the block "jeu" with the names of all regions, without the list of all known ROMs
    same_content: bool  # False: a hit by the file name, which ScreenScraper also makes of an "x.zip"
    asked: datetime

    @property
    def no_game(self) -> bool:
        """Whether this very content is no game (a test, an application). A hit by the name says nothing about
        it: files ScreenScraper does not know come back as "#NONGAME" too."""
        return self.same_content and str(self.data.get("notgame")).casefold() == "true"


class AnswerStore:
    """The answers and the checksums, in the database of the game repository.

    The tables are created here and not with the others: an older program opens the database as before, and
    one that never asks ScreenScraper never gets them.
    """

    _SCHEMA = """
    CREATE TABLE IF NOT EXISTS scraper_checksums (
        sha256 TEXT PRIMARY KEY,
        crc TEXT NOT NULL,
        md5 TEXT NOT NULL,
        sha1 TEXT NOT NULL,
        size INTEGER NOT NULL
    );
    -- sha256: of the content asked for; system: ScreenScraper's number; game: NULL if it is not known there;
    -- data: the answer as zlib-packed JSON
    CREATE TABLE IF NOT EXISTS scraper_answers (
        sha256 TEXT NOT NULL,
        system INTEGER NOT NULL,
        game INTEGER,
        same_content INTEGER NOT NULL DEFAULT 0,
        asked TEXT NOT NULL,
        data BLOB,
        PRIMARY KEY (sha256, system)
    );
    -- the checksum of a file where the scan has none (a ZIP itself, most plain files), good while size and time stay
    CREATE TABLE IF NOT EXISTS scraper_files (
        folder TEXT NOT NULL,
        rom TEXT NOT NULL,
        size INTEGER,
        mtime_ns INTEGER,
        sha256 TEXT NOT NULL,
        PRIMARY KEY (folder, rom)
    );
    """

    def __init__(self, collection):
        self._db = collection._db
        with self._db:
            self._db.executescript(self._SCHEMA)

    def checksums(self, sha256: str) -> Checksums | None:
        row = self._db.execute("SELECT sha256, crc, md5, sha1, size FROM scraper_checksums WHERE sha256 = ?",
                               (sha256,)).fetchone()
        return Checksums(*row) if row else None

    def save_checksums(self, checksums: Checksums) -> None:
        with self._db:
            self._db.execute("INSERT OR REPLACE INTO scraper_checksums (sha256, crc, md5, sha1, size) "
                             "VALUES (?, ?, ?, ?, ?)",
                             (checksums.sha256, checksums.crc, checksums.md5, checksums.sha1, checksums.size))

    def file_checksum(self, folder: str, rom: str, size: int | None, mtime_ns: int | None) -> str | None:
        row = self._db.execute("SELECT sha256 FROM scraper_files WHERE folder = ? AND rom = ? AND size = ? "
                               "AND mtime_ns = ?", (folder, rom, size, mtime_ns)).fetchone()
        return row[0] if row else None

    def save_file_checksum(self, folder: str, rom: str, size: int | None, mtime_ns: int | None, sha256: str) -> None:
        with self._db:
            self._db.execute("INSERT OR REPLACE INTO scraper_files (folder, rom, size, mtime_ns, sha256) "
                             "VALUES (?, ?, ?, ?, ?)", (folder, rom, size, mtime_ns, sha256))

    def answer(self, sha256: str, system: int, now: datetime | None = None) -> Answer | None:
        """The kept answer; None if there is none, or "not known" is so old that it is worth asking again."""
        row = self._db.execute("SELECT game, data, same_content, asked FROM scraper_answers "
                               "WHERE sha256 = ? AND system = ?", (sha256, system)).fetchone()
        if row is None:
            return None
        game, data, same, asked = row
        asked = datetime.fromisoformat(asked)
        if game is None and (now or datetime.now()) - asked >= timedelta(days=UNKNOWN_DAYS):
            return None
        return Answer(game, json.loads(zlib.decompress(data)) if data else {}, bool(same), asked)

    def save_answer(self, sha256: str, system: int, answer: Answer) -> None:
        data = zlib.compress(json.dumps(answer.data, ensure_ascii=False).encode("utf-8")) if answer.data else None
        with self._db:
            self._db.execute("INSERT OR REPLACE INTO scraper_answers (sha256, system, game, same_content, asked, data) "
                             "VALUES (?, ?, ?, ?, ?, ?)",
                             (sha256, system, answer.game, int(answer.same_content),
                              answer.asked.isoformat(timespec="seconds"), data))


def look_up(client: Client, store: AnswerStore, path: Path, system: int, member: str | None = None,
            sha256: str | None = None, now: datetime | None = None) -> Answer | None:
    """What ScreenScraper says about a file, or one file inside a ZIP: the kept answer, else a new request.

    A console game in a ZIP is asked for by its member: ScreenScraper knows few checksums of ZIP files. An
    arcade game is its ZIP, which is found by its name.

    sha256: the content's checksum of the last scan, if known; then a kept answer needs no reading of the file.
    None: the file cannot be read. An error other than "not known" is raised, and nothing is kept.
    """
    checksums = None
    if sha256 is None:
        checksums = checksums_of(path, member)
        if checksums is None:
            return None
        sha256 = checksums.sha256
    if kept := store.answer(sha256, system, now):
        return kept
    checksums = checksums or store.checksums(sha256) or checksums_of(path, member)
    if checksums is None:
        return None
    store.save_checksums(checksums)
    if checksums.sha256 != sha256 and (kept := store.answer(checksums.sha256, system, now)):
        return kept  # the file has changed since the scan
    now = now or datetime.now()
    with client.alone((checksums.sha256, system)):
        if kept := store.answer(checksums.sha256, system, now):
            return kept  # the same content elsewhere, asked for at the same time
        try:
            game = client.find_game(checksums, system, member or Path(path).name)
        except ScreenScraperError as error:
            if error.kind != NOT_FOUND:
                raise
            answer = Answer(None, {}, False, now)
        else:
            same = same_content(game, checksums)
            answer = Answer(_number(game["id"]), {key: value for key, value in game.items() if key != "roms"}, same, now)
        store.save_answer(checksums.sha256, system, answer)
    return answer
