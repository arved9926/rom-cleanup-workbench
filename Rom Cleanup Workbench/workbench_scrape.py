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

"""What ScreenScraper's answers mean to our database (Merkliste 163, docs/screenscraper-plan.md).

Which system a folder is there, whether an answer belongs to the file at all, which of our fields it can fill
and which media to load. Like a collection that only gives information and media, ScreenScraper fills gaps:
nothing that is there is replaced, and what was edited by hand stays. The requests are made by
workbench_screenscraper. The runs over many games are in workbench_scrape_run.
"""
from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

from rom_cleanup_workbench import game_key, normalize, parse_tag_groups
from workbench_enrich import DONOR, is_arcade_folder
from workbench_platforms import system_of
from workbench_screenscraper import Answer, AnswerStore, Client, checksums_of, look_up

SOURCE = "ScreenScraper"  # the name of the source in donor_json ("ScreenScraper/<system>/<game>") and its folder
ARCADE_NUMBER = 75  # "Mame", the parent of every arcade system there: finds the games of all boards

# Our standard names (workbench_platforms) -> ScreenScraper's number, from its systemesListe of 2026-12-18.
_NUMBERS = """
nes 3, nesh 3, fds 106, snes 4, snesh 4, snes-hacks 4, satellaview 107, sufami 108, snesmsu1 210, n64 14, n64dd 122,
gb 9, gbh 9, sgb 127, gbc 10, gbch 10, gba 12, gbah 12, nds 15, 3ds 17, virtualboy 11, gameandwatch 52, pokemini 211,
gc 13, gamecube 13, wii 16, wiiu 18, switch 225,
mastersystem 2, megadrive 1, megadrive-japan 1, megadriveh 1, genesish 1, segacd 20, sega32x 19, gamegear 21, ggh 21,
sg1000 109, sc-3000 109, sc3000 109, markiii 2, genh 1, gamegearh 21, saturn 22, dreamcast 23, pico 250,
psx 57, ps2 58, ps3 59, psp 61, psvita 62, vita 62,
pcengine 31, pcenginecd 114, tg-cd 114, supergrafx 105, pcfx 72, pc88 221, pc98 208,
neogeo 142, neogeocd 70, ngp 25, ngpc 82, wswan 45, wswanc 46,
naomi 56, naomi2 230, naomigd 227, atomiswave 53, model2 54, model3 55, hikaru 258, daphne 49, pgm 75,
pgm2 75, capcom 75, cps 75,
atari2600 26, atari5200 40, atari7800 41, atari800 43, atarixegs 43, xegs 43, lynx 28, jaguar 27, atarijaguarcd 171,
jaguarcd 171, atarist 42, amiga500 64, amiga600 64, amiga1200 111, amigacd32 130, cd32 130, amigacdtv 129, cdtv 129,
c64 66, c16 99, plus4 99, c20 73, pet 240, msx1 113, msx2 116, msx2+ 117, msxturbor 118, amstradcpc 65,
amstradgx4000 87, gx4000 87, zxspectrum 76, spectrum 76, ti99 205, ti994a 205, zx81 77, x68000 79, x1 220,
fm7 97, fmtowns 253, apple2 86, apple2gs 217, oric 131,
colecovision 48, intellivision 115, vectrex 102, channelf 80, odyssey2 104, videopac 104, astrocde 44, astrocade 44,
3do 29, cdi 133, xbox 32, xbox360 33, supervision 207, megaduck 90, gamecom 121, arduboy 263, uzebox 216,
dos 135, scummvm 123, easyrpg 231, openbor 214, pico8 234, tic80 222, lutro 206, solarus 223, wasm4 262
"""
NUMBERS = {name: int(number) for name, number in (entry.split() for entry in _NUMBERS.replace("\n", " ").split(",")
                                                  if entry.strip())}


def system_number(folder: str, assigned: str | None = None) -> int | None:
    """ScreenScraper's number for a platform folder ("snes", "famicom/# PT-BR #", "+Device|SFC"); None if it knows
    no such system (ports, collections). assigned: the system set by hand, which wins."""
    if assigned:
        names = [assigned]
    else:
        names = list(reversed(PurePosixPath(folder.rsplit("|", 1)[-1]).parts))
    for name in names:
        standard = system_of(name) or name.strip().casefold()
        if standard in NUMBERS:
            return NUMBERS[standard]
        if is_arcade_folder(name):
            return ARCADE_NUMBER
    return None


# Which answer belongs to the file -------------------------------------------------------------------

def fits(answer: Answer, file_name: str) -> bool:
    """Whether an answer is about this file. The same content always is. A hit by the name counts only if a
    name or the file there is ours by the rules: ScreenScraper also finds something for names it does not know."""
    if answer.game is None:
        return False
    if answer.same_content:
        return True
    if _is_no_game(answer):
        return False
    known = str((answer.data.get("rom") or {}).get("romfilename") or "")
    if known and Path(known).stem.casefold() == Path(file_name).stem.casefold():
        return True  # an arcade ZIP, "mtrap.zip"
    title = game_key(parse_tag_groups(file_name)[0])
    names = [entry.get("text") for entry in _entries(answer.data, "noms")]
    return bool(title) and title in {game_key(str(name)) for name in names if name}


def _is_no_game(answer: Answer) -> bool:
    return str(answer.data.get("notgame")).casefold() == "true"


def find(client: Client, store: AnswerStore, path: Path, system: int, arcade: bool = False,
         members: list[tuple[str, str | None]] | None = None, sha256: str | None = None, now=None,
         on_checksum=None) -> Answer | None:
    """The answer about a ROM file, if it fits; else one with game None. None: the file cannot be read.

    members: (name, sha256) of the files in a ZIP, as the scan knows them. A console game in a ZIP is asked for by
    its content and, if that is not known, once more by the ZIP itself; an arcade game is its ZIP.
    on_checksum(sha256): called with the file's own checksum if it had to be computed.
    """
    path = Path(path)

    def ask(member: str | None, sha: str | None) -> Answer | None:
        if sha is None:
            checksums = checksums_of(path, member)
            if checksums is None:
                return None
            store.save_checksums(checksums)
            sha = checksums.sha256
            if member is None and on_checksum is not None:
                on_checksum(sha)
        return look_up(client, store, path, system, member=member, sha256=sha, now=now)

    return _choose(_tries(path, arcade, members, sha256), ask)


def kept(store: AnswerStore, path: Path, system: int, arcade: bool = False,
         members: list[tuple[str, str | None]] | None = None, sha256: str | None = None, now=None) -> Answer | None:
    """What find would say without a single request and without reading the file; None: it has to ask."""
    def remembered(_member: str | None, sha: str | None) -> Answer:
        answer = store.answer(sha, system, now) if sha else None
        if answer is None:
            raise LookupError
        return answer

    try:
        return _choose(_tries(Path(path), arcade, members, sha256), remembered)
    except LookupError:
        return None


def _tries(path: Path, arcade: bool, members, sha256: str | None) -> list[tuple[str | None, str | None, str]]:
    """What to ask for, the likeliest first: (the file in the ZIP or None, its checksum, the file's name)."""
    tries = [(None, sha256, path.name)]
    if not arcade and members and len(members) == 1:
        tries.insert(0, (*members[0], path.name))
    return tries


def _choose(tries, answer_of) -> Answer | None:
    by_name = unknown = None
    for member, sha, file_name in tries:
        answer = answer_of(member, sha)
        if answer is None:
            continue
        if answer.same_content:
            return answer
        if fits(answer, file_name) or (member and fits(answer, member)):
            by_name = by_name or answer
        else:
            unknown = unknown or Answer(None, {}, False, answer.asked)
    return by_name or unknown


# What an answer gives -------------------------------------------------------------------------------

# What the user can pick in the settings; a game lacking one of the picked is a gap.
FIELDS = ("description", "rating", "players", "publisher", "release_date", "developer", "genre")
MEDIA = ("boxart", "video", "image", "wheel", "manual")
DEFAULT_WANTED = frozenset({"description", "rating", "players", "publisher", "release_date", "boxart", "video"})

# Our media categories -> the categories that already serve that purpose, and ScreenScraper's kinds, the first wins.
# The smaller "normalized" video: the server sends 128 KB a second to a normal account.
_SERVED_BY = {
    "boxart": {"boxart", "box", "cover"},
    "video": {"video"},
    "image": {"image", "screenshot", "snap", "mix", "miximage", "titleshot", "titlescreen", "title"},
    "wheel": {"wheel", "logo", "marquee"},
    "manual": {"manual"},
}
_KINDS = {"boxart": ("box-2D",), "video": ("video-normalized", "video"), "image": ("ss", "sstitle"),
          "wheel": ("wheel", "wheel-hd"), "manual": ("manuel",)}
# Our regions (normalized) -> ScreenScraper's short names.
_REGION_CODES = {normalize(name): code for name, code in (
    ("USA", "us"), ("Europe", "eu"), ("Japan", "jp"), ("Germany", "de"), ("France", "fr"), ("Italy", "it"),
    ("Spain", "sp"), ("World", "wor"), ("Korea", "kr"), ("Brazil", "br"), ("Asia", "asi"), ("China", "cn"),
    ("Taiwan", "tw"), ("Australia", "au"), ("Canada", "ca"), ("UK", "uk"), ("Netherlands", "nl"), ("Sweden", "se"))}


def region_codes(file_name: str, config) -> list[str]:
    """ScreenScraper's regions, the best first: the file's own, then those of the rules, then the world's."""
    wanted = [tag for group in parse_tag_groups(file_name)[1] for tag in group] + list(config.region_priority)
    codes = [_REGION_CODES.get(config.canonical(name)) or _REGION_CODES.get(normalize(name)) for name in wanted]
    return list(dict.fromkeys([code for code in codes if code] + ["wor"]))


def missing(info: dict | None, wanted=DEFAULT_WANTED) -> list[str]:
    """Which of the wanted fields and media a game lacks; info: its entry of Collection.game_info. What was
    edited by hand is no gap, also if it was emptied. info["doubted"]: media that show something else."""
    from workbench_gamelist import is_box_art

    info = info or {}
    edited = info.get("edited") or set()
    media = info.get("media") or {}
    doubted = info.get("doubted") or {}
    have = set(media)
    if isinstance(media, dict) and any(map(is_box_art, media.get("image") or ())):
        have.add("boxart")
    return [name for name in FIELDS if name in wanted and name not in edited and info.get(name) in (None, "")] + [
        name for name in MEDIA if name in wanted and (name in doubted or not have & _SERVED_BY[name])]


@dataclass
class Gift:
    """What an answer gives a game: values (column -> value) and media (category -> the medium's entry)."""

    values: dict = field(default_factory=dict)
    media: dict = field(default_factory=dict)


def translate(data: dict, gaps: list[str], languages: list[str], regions: list[str]) -> Gift:
    """What the block "jeu" of an answer has for the gaps. languages and regions: the best first."""
    readers = {
        "description": lambda: _text(_by_code(_entries(data, "synopsis"), "langue", languages)),
        "rating": lambda: _rating(_text(data.get("note"))),
        "players": lambda: _text(data.get("joueurs")),
        "publisher": lambda: _text(data.get("editeur")),
        "developer": lambda: _text(data.get("developpeur")),
        "release_date": lambda: _release_date(_entries(data, "dates"), regions),
        "genre": lambda: _genre(_entries(data, "genres"), languages),
    }
    gift = Gift()
    for column, read in readers.items():
        if column in gaps and (value := read()) not in (None, ""):
            gift.values[column] = value
    for category in MEDIA:
        if category in gaps and (medium := _medium(_entries(data, "medias"), _KINDS[category], regions)):
            gift.media[category] = medium
    return gift


def _entries(data: dict, name: str) -> list[dict]:
    value = data.get(name)
    if isinstance(value, dict):
        value = list(value.values())
    return [entry for entry in value if isinstance(entry, dict)] if isinstance(value, list) else []


def _text(entry) -> str | None:
    """The text of an entry, without HTML's entities and with plain line ends."""
    if not isinstance(entry, dict) or entry.get("text") is None:
        return None
    text = html.unescape(html.unescape(str(entry["text"])))  # some texts are escaped twice
    return re.sub(r"\r\n?", "\n", text).strip() or None


def _by_code(entries: list[dict], key: str, codes: list[str]) -> dict | None:
    """The entry of the first code there is; None without one of them."""
    return next((entry for code in codes for entry in entries if entry.get(key) == code and entry.get("text")), None)


def _rating(text: str | None) -> float | None:
    try:
        value = float((text or "").replace(",", "."))
    except ValueError:
        return None
    return round(value / 20, 2) if 0 <= value <= 20 else None


def _release_date(dates: list[dict], regions: list[str]) -> str | None:
    """YYYY-MM-DD, as the database has it; a date that only names the year or month begins there. The date of the
    best region, else the earliest."""
    from workbench_gamelist import plausible_date

    found = {}
    for entry in dates:
        match = re.fullmatch(r"(\d{4})(?:-(\d{2}))?(?:-(\d{2}))?", str(entry.get("text") or "").strip())
        if match and match[1] != "0000":
            month, day = (part if part and part != "00" else "01" for part in match.group(2, 3))
            known = plausible_date(f"{match[1]}-{month}-{day}")
            if known is not None:
                found.setdefault(entry.get("region"), known)
    return next((found[region] for region in regions if region in found), min(found.values(), default=None))


def _genre(genres: list[dict], languages: list[str]) -> str | None:
    """The names of the genres, "Sports / Wrestling"; not "Sports" as well, the genre it belongs to."""
    parents = {str(entry.get("parentid")) for entry in genres}
    names = [_text(_by_code(_entries(entry, "noms"), "langue", [*languages, "en"]))
             for entry in genres if str(entry.get("id")) not in parents]
    return ", ".join(dict.fromkeys(name for name in names if name)) or None


def _medium(media: list[dict], kinds, regions: list[str]) -> dict | None:
    """The medium of the first kind there is: of the best region, else of any, ScreenScraper's own ("ss") last."""
    places = {region: place for place, region in enumerate(regions)}
    for kind in kinds:
        found = [entry for entry in media if entry.get("type") == kind and entry.get("url")]
        if found:
            return min(found, key=lambda entry: places.get(entry.get("region"),
                                                           len(places) + (entry.get("region") == "ss")))
    return None


# Filling a game -------------------------------------------------------------------------------------

def media_folder(collection) -> Path:
    """Where ScreenScraper's media are kept: in the game repository, like those of other collections."""
    from workbench_golden import DONOR_MEDIA_FOLDER

    return collection.repository.folder.absolute() / DONOR_MEDIA_FOLDER / SOURCE


def fill(client: Client, collection, folder: str, rom: str, answer: Answer, system: int, config, languages,
         wanted=DEFAULT_WANTED, info: dict | None = None, before_writing=None) -> Gift:
    """Fills the gaps of a game from a fitting answer: loads the media, then writes the database at once.

    before_writing(): called once everything is loaded and there is something to write.
    info: the game's entry, if the caller has read it. Returns what was filled, media as category -> path.
    Whatever is raised (the day used up, stopped), the game is then unchanged; media loaded before stay
    and are not loaded again.
    """
    if info is None:
        info = collection.game_info(folder).get(rom)
    if answer.game is None or answer.no_game:
        return Gift()
    gift = translate(answer.data, missing(info, wanted), languages, region_codes(PurePosixPath(rom).name, config))
    place = media_folder(collection) / str(system)
    loaded = {}
    for category, medium in gift.media.items():
        if path := _load(client, medium, place, answer.game):
            loaded[category] = path
    media, doubted = (info or {}).get("media") or {}, (info or {}).get("doubted") or {}
    pictures = {path for name in _SERVED_BY["image"] & set(media) for path in media[name]}
    if "boxart" in loaded and "image" not in loaded and pictures <= set(doubted.values()):
        loaded["image"] = loaded["boxart"]  # else the game has no picture in Batocera and Knulli
    gift.media = loaded
    if gift.values or loaded:
        paths = [(category, path.as_posix()) for category, path in loaded.items()]
        if before_writing is not None:
            before_writing()
        with collection._db:
            collection.enrich(folder, rom, gift.values, None, paths, f"{SOURCE}/{system}/{answer.game}", DONOR)
            # kept in the repository from the start: discarding then removes the files too
            collection._db.executemany("UPDATE media SET kept_from = path WHERE origin = 'donor' AND path = ? "
                                       "AND kept_from IS NULL", [(path,) for _category, path in paths])
            if replaced := [doubted[name] for name in loaded if name in doubted]:
                collection.put_last(folder, rom, replaced)
    return gift


def _load(client: Client, medium: dict, place: Path, game: int) -> Path | None:
    """The file of a medium; loaded only once, also for several versions of a game."""
    region = f"-{medium['region']}" if medium.get("region") else ""
    name = re.sub(r"[^\w-]", "_", f"{game}-{medium['type']}{region}")
    with client.alone(place / name):
        for suffix in (".png", ".jpg", ".mp4", ".pdf", ".gif"):
            if (place / (name + suffix)).is_file():
                return place / (name + suffix)
        return client.medium(medium["url"], place / name)
