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

"""Profiles of the targets: which games of the golden copy go to a device, and where.

A profile names, positively, what it takes: platforms (folders of the golden copy; none named: all),
the years their consoles came out (from - to), genres (Recalbox's list: a main genre takes its sub genres),
the metadata a game must have (description, picture, video, rating, players: all ticked ones), the stars a
game must have at least (Merkliste 30) and a size the whole may reach, filled by rating (best first; no rating or
0 last). All conditions hold together. A game locked by hand (Merkliste 29) goes into no profile. A game without the information a condition asks for (no genre, a console of unknown year)
stays out. The profile's export goes to Targets/<device>/<profile>/ (workbench_export).

The selection reads the golden copy as it is: the database's list of its files and its gamelist.xml files.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

_NOT_IN_NAMES = set('<>:"/\\|?*')

# Genre texts of scrapers and frontends that are not the names of Recalbox's list, by genre number.
GENRE_SYNONYMS = {
    0x0100: ("action game",),
    0x0101: ("platform", "platformer", "platformers", "plateforme", "plataformas", "piattaforme", "jump'n'run",
             "jump and run", "jump 'n' run"),
    0x0103: ("fps", "first person shooter", "first-person shooter", "shooter / first person"),
    0x0104: ("shoot'em up", "shoot 'em up", "shoot em up", "shoot-'em-up", "shmup", "shooter", "vertical shooter",
             "horizontal shooter", "shoot'em up / vertical", "shoot'em up / horizontal"),
    0x0105: ("lightgun", "light gun", "lightgun shooter", "gun shooter"),
    0x0106: ("fighting", "fighter", "versus fighting", "combat", "lucha", "baston"),
    0x0107: ("beat'em up", "beat 'em up", "beat em up", "brawler"),
    0x0200: ("adventure game", "aventure", "aventura", "avventura"),
    0x0201: ("text adventure", "interactive fiction"),
    0x0202: ("point and click", "point & click", "point'n'click", "graphic adventure"),
    0x0300: ("role playing game", "role-playing game", "role-playing", "role playing", "rpg", "jeu de rôle",
             "juego de rol", "gioco di ruolo"),
    0x0301: ("action rpg", "action role-playing", "arpg"),
    0x0305: ("jrpg", "japanese rpg"),
    0x0400: ("simulator",),
    0x0404: ("flight simulator", "flight", "vehicle simulation"),
    0x0500: ("strategy game", "stratégie", "estrategia", "strategia"),
    0x0505: ("rts", "real-time strategy", "real time strategy"),
    0x0506: ("tbs", "turn-based strategy", "turn based strategy"),
    0x0600: ("sport", "sports game"),
    0x0601: ("racing", "race", "driving", "course", "carreras", "corse", "racing / driving"),
    0x0700: ("flipper", "pinball game"),
    0x0800: ("board game", "tabletop"),
    0x0B00: ("puzzle", "logic", "puzzle game", "réflexion", "rompecabezas", "rompicapo"),
    0x0C00: ("party game",),
    0x0D00: ("quiz",),
    0x0F00: ("compilation", "collection"),
    0x1100: ("educational", "education", "edutainment"),
}


@dataclass
class Profile:
    """A profile of a target: its name (the folder below Targets/<device>), its device and what it takes."""

    name: str
    backend: str
    platforms: list = field(default_factory=list)  # folders of the golden copy; empty: all
    year_from: int | None = None
    year_to: int | None = None
    genres: list = field(default_factory=list)  # genre numbers; a main genre (0x0100) takes its sub genres
    max_bytes: int | None = None
    metadata: list = field(default_factory=list)  # of PROFILE_METADATA: a game must have each of them
    min_stars: float | None = None  # stars a game must have at least (0.5 to 5; the rating 0 to 1 is 0 to 5 stars)
    # Where the export goes (Merkliste 35): the folder that receives the platform folders (an SD card's ROMs)
    # and, for Android, ES-DE's folder; None: Targets/<device>/<profile>/<ROMs> and .../ES-DE.
    games_dir: str | None = None
    esde_dir: str | None = None
    doubles: str | None = None  # the same game several times in a folder: None all, else of DOUBLES (Merkliste 155)
    checked: str | None = None  # what the lists of known games say (P1): None all, else of CHECKED
    # x and k on the golden copy's page (Merkliste 153): "nes/Contra.nes" -> brought in (True) or left out (False)
    # whatever the rules say. None: not asked for (a form does not know them), saving keeps the stored ones.
    by_hand: dict | None = None
    # Where a game has a single picture: with the stars, players and year below it (workbench_composed, 323). A profile
    # stored before does not say it and gets it too.
    composed: bool = True
    leave_out: list = field(default_factory=list)  # of TRANSFERS: what the target does not get (Merkliste 164)
    # The ID its exports leave on the card (workbench_cards, Merkliste 264); the first export gives it. None: a form
    # does not know it, saving keeps the stored one.
    target_id: str | None = None

    def rules(self) -> dict:
        return {"platforms": self.platforms, "year_from": self.year_from, "year_to": self.year_to,
                "genres": self.genres, "max_bytes": self.max_bytes, "metadata": self.metadata,
                "min_stars": self.min_stars, "games_dir": self.games_dir, "esde_dir": self.esde_dir,
                "doubles": self.doubles, "checked": self.checked, "by_hand": self.by_hand or {}, "leave_out": self.leave_out,
                "composed": self.composed,
                "target_id": self.target_id}


DOUBLES = ("larger", "smaller")  # of a game that is there several times only the larger or the smaller one
CHECKED = ("verified",)  # only games whose files are in the lists; what no list can judge goes along


# The metadata a profile can ask for, in the order of the form (names of workbench_db.METADATA_WEIGHTS).
PROFILE_METADATA = ("description", "image", "video", "manual", "rating", "players")

# What a profile can leave out of the export, in the order of the form (Merkliste 164). The name, the region and what
# a frontend needs (favorite, hidden ...) always go along. What is stored is what stays out, so a profile made before
# transfers everything as it did.
TRANSFERS = ("description", "rating", "players", "details", "boxart", "image", "logo", "video", "manual", "other")
_TRANSFER_FIELDS = {"description": ("description",), "rating": ("rating",), "players": ("players",),
                    "details": ("release_date", "developer", "publisher", "genre")}


def transfer_group(category: str, path: str) -> str:
    """Which of TRANSFERS a medium belongs to: a film by its extension (a "snap" may be one), else by its category."""
    from workbench_db import _METADATA_MEDIA
    from workbench_gamelist import VIDEO_EXTENSIONS

    if PurePosixPath(path).suffix.casefold() in VIDEO_EXTENSIONS:
        return "video"
    for group in ("boxart", "image", "video", "manual"):
        if category in _METADATA_MEDIA[group]:
            return group
    return "logo" if category in ("wheel", "logo", "marquee") else "other"


def transferred(item: dict, leave_out) -> dict:
    """A game's gamelist entry without what the profile leaves out (TRANSFERS); the entry itself stays as it is."""
    if not leave_out:
        return item
    fields = {column for group in leave_out for column in _TRANSFER_FIELDS.get(group, ())}
    result = {key: value for key, value in item.items() if key not in fields}
    if "details" in leave_out:
        result["extra"] = [entry for entry in item.get("extra") or [] if entry[0] != "genreid"]
    media = {category: [path for path in paths if transfer_group(category, path) not in leave_out]
             for category, paths in (item.get("media") or {}).items()}
    result["media"] = {category: paths for category, paths in media.items() if paths}
    return result


def name_problem(name: str) -> str | None:
    """Why a profile cannot have this name (it becomes a folder), or None."""
    from translations import tr

    name = name.strip()
    if not name:
        return tr("profile.name_empty")
    if set(name) & _NOT_IN_NAMES or name.endswith(".") or name.startswith("."):
        return tr("profile.name_invalid", name=name)
    return None


def profile_from_form(name: str, backend: str, platforms, year_from: str, year_to: str, size_gb: str,
                      genres, metadata=(), stars: str = "", games_dir: str = "", esde_dir: str = "",
                      doubles: str | None = None, transfer=TRANSFERS, checked: str | None = None,
                      composed: bool = True) -> Profile:
    """The profile as a form (window or terminal) has it filled in: years and size as typed; transfer: what is ticked
    to go along. ValueError with a message for the user if a value is wrong."""
    from translations import tr

    problem = name_problem(name)
    if problem:
        raise ValueError(problem)
    years = []
    for text in (year_from.strip(), year_to.strip()):
        if text and not (text.isdigit() and 1950 <= int(text) <= 2100):
            raise ValueError(tr("profile.year_invalid", value=text))
        years.append(int(text) if text else None)
    size_text = size_gb.strip().replace(",", ".")
    try:
        size = float(size_text) if size_text else None
    except ValueError:
        raise ValueError(tr("profile.size_invalid", value=size_text)) from None
    if size is not None and size <= 0:
        raise ValueError(tr("profile.size_invalid", value=size_text))
    stars_text = stars.strip().replace(",", ".")
    try:
        min_stars = float(stars_text) if stars_text else None
    except ValueError:
        raise ValueError(tr("profile.stars_invalid", value=stars_text)) from None
    if min_stars is not None and not 0 < min_stars <= 5:
        raise ValueError(tr("profile.stars_invalid", value=stars_text))
    folders = []
    for text in (games_dir.strip().strip('"'), esde_dir.strip().strip('"')):
        if text and not Path(text).is_absolute():
            raise ValueError(tr("profile.folder_invalid", value=text))
        folders.append(text or None)
    return Profile(name.strip(), backend, platforms=sorted(platforms, key=str.casefold), year_from=years[0],
                   year_to=years[1], genres=sorted(int(number) for number in genres),
                   max_bytes=int(size * 1024 ** 3) if size else None,
                   metadata=[name for name in PROFILE_METADATA if name in set(metadata)], min_stars=min_stars,
                   games_dir=folders[0], esde_dir=folders[1] if backend in ("anbernic_android", "muos") else None,
                   doubles=doubles if doubles in DOUBLES else None,
                   checked=checked if checked in CHECKED else None,
                   composed=bool(composed),
                   leave_out=[name for name in TRANSFERS if name not in set(transfer)])


def one_picture(backend: str) -> bool:
    """Whether the device shows a single picture per game: only then the form offers to put it together (323)."""
    from workbench_platforms import ANBERNIC_LINUX, RGLAUNCHER, base_backend

    return base_backend(backend) in (ANBERNIC_LINUX, RGLAUNCHER)


def genre_items() -> list[tuple[int, int | None]]:
    """The genres for a form: (number, its main genre or None), each main genre followed by its sub genres."""
    from workbench_genres import GENRES

    items = []
    for number in GENRES:
        if number and number & 0xFF == 0:
            items.append((number, None))
            items += [(sub, number) for sub in GENRES if sub & 0xFF00 == number and sub & 0xFF]
    return items


def load_profiles(root: Path) -> list[Profile]:
    from workbench_db import Collection

    with Collection(root) as collection:
        rows = collection._db.execute("SELECT name, backend, rules_json FROM profiles").fetchall()
    profiles = []
    lists = ("platforms", "genres", "metadata", "leave_out")
    keys = ("platforms", "year_from", "year_to", "genres", "max_bytes", "metadata", "min_stars", "games_dir", "esde_dir",
            "doubles", "checked", "leave_out", "target_id")
    for name, backend, rules in rows:
        values = json.loads(rules or "{}")
        profiles.append(Profile(name, backend, by_hand=values.get("by_hand") or {},
                                composed=values.get("composed") is not False,
                                **{key: values.get(key) or ([] if key in lists else None) for key in keys}))
    return sorted(profiles, key=lambda profile: profile.name.casefold())


def save_profile(root: Path, profile: Profile, old_name: str | None = None) -> None:
    """Stores the profile; old_name: the name it had (a renamed profile replaces its old entry)."""
    from workbench_db import Collection

    problem = name_problem(profile.name)
    if problem:
        raise ValueError(problem)
    profile.name = profile.name.strip()
    with Collection(root) as collection, collection._db:
        others = [name for (name,) in collection._db.execute("SELECT name FROM profiles")
                  if name != old_name and name.casefold() == profile.name.casefold()]
        if others:
            from translations import tr

            raise ValueError(tr("profile.name_taken", name=profile.name))
        if old_name is not None:
            if profile.by_hand is None:  # the games chosen by hand stay with the profile, also under a new name
                stored = collection._db.execute("SELECT rules_json FROM profiles WHERE name = ?", (old_name,)).fetchone()
                profile.by_hand = json.loads(stored[0] or "{}").get("by_hand") if stored else None
            if profile.target_id is None:
                profile.target_id = _stored_id(collection, old_name)
            collection._db.execute("DELETE FROM profiles WHERE name = ?", (old_name,))
        collection._db.execute("INSERT OR REPLACE INTO profiles (name, backend, rules_json) VALUES (?, ?, ?)",
                               (profile.name, profile.backend, json.dumps(profile.rules())))


def _stored_id(collection, name: str) -> str | None:
    stored = collection._db.execute("SELECT rules_json FROM profiles WHERE name = ?", (name,)).fetchone()
    return json.loads(stored[0] or "{}").get("target_id") if stored else None


def target_id(root: Path, profile: Profile) -> str | None:
    """The ID of the device, None before its first export."""
    from workbench_db import Collection

    if profile.target_id is None:
        with Collection(root) as collection:
            profile.target_id = _stored_id(collection, profile.name)
    return profile.target_id


def keep_target_id(root: Path, name: str, ident: str) -> None:
    """Notes the ID with the stored device; its rules stay as they are."""
    from workbench_db import Collection

    with Collection(root) as collection, collection._db:
        stored = collection._db.execute("SELECT rules_json FROM profiles WHERE name = ?", (name,)).fetchone()
        if stored:
            collection._db.execute("UPDATE profiles SET rules_json = ? WHERE name = ?",
                                   (json.dumps({**json.loads(stored[0] or "{}"), "target_id": ident}), name))


def delete_profile(root: Path, name: str) -> None:
    from workbench_db import Collection

    with Collection(root) as collection, collection._db:
        collection._db.execute("DELETE FROM profiles WHERE name = ?", (name,))



def choose_by_hand(root: Path, selection: "Selection", choices, take: bool | None) -> int:
    """x (take False) and k (True) with a profile chosen (Merkliste 153): these games are left out of it or brought
    into it, for this profile only; None: as its rules say again. A choice that only says what the rules say is not
    kept, so that x after k brings the rules back. A game locked for every export stays out. Returns how many games
    changed; their place in the size limit and beside the other versions of a game shows when the profile's games
    are chosen again."""
    profile = selection.profile
    by_hand, changed = dict(profile.by_hand or {}), 0
    for choice in choices:
        if choice.reason == "locked":
            continue
        path, before = f"{choice.folder}/{choice.rom}", (choice.by_hand, choice.reason)
        if take is None:
            by_hand.pop(path, None)
            choice.by_hand, choice.reason = None, choice.rule
        elif take != (choice.reason is None) or (choice.by_hand is not None and choice.by_hand != take):
            # the rules alone take it, and neither the size nor another version of the game keeps it out
            ruled = choice.rule is None and not profile.max_bytes and not profile.doubles if take \
                else choice.rule is not None and not choice.parent_of
            if ruled:
                by_hand.pop(path, None)
            else:
                by_hand[path] = take
            choice.by_hand = by_hand.get(path)
            choice.reason = None if take else choice.rule if ruled else "hand"
        changed += (choice.by_hand, choice.reason) != before
    if changed:
        profile.by_hand = by_hand
        save_profile(root, profile, old_name=profile.name)
    return changed


# Genres -----------------------------------------------------------------------------------------------

def _fold(text: str) -> str:
    return " ".join(text.replace("’", "'").split()).casefold()


_TEXTS: dict[str, int] | None = None


def _genre_texts() -> dict[str, int]:
    """Genre text -> genre number: the names of Recalbox's list in every language, and GENRE_SYNONYMS."""
    global _TEXTS
    if _TEXTS is None:
        from translations import LANGUAGES
        from workbench_genres import GENRES

        texts = {}
        for number, key in GENRES.items():
            if number == 0:
                continue
            for language in LANGUAGES.values():
                name = language.get(f"genre.{key}")
                if not name:
                    continue
                texts.setdefault(_fold(name), number)
                bare = re.sub(r"\s*\([^)]*\)\s*$", "", name)  # "Rollenspiel (alle)" is also "Rollenspiel"
                texts.setdefault(_fold(bare), number)
                for part in re.split(r"\s+[-/:]\s+", bare)[1:]:  # "Action - Platform": "Platform" as well
                    texts.setdefault(_fold(part), number)
        for number, names in GENRE_SYNONYMS.items():
            for name in names:
                texts.setdefault(_fold(name), number)
        _TEXTS = texts
    return _TEXTS


def genre_number(item: dict) -> int | None:
    """A game's genre: its <genreid>, else its genre text compared with Recalbox's names and usual scraper
    spellings. A text naming several genres ("Action / Platform") gives the most exact one that is known."""
    for tag, text, _attributes in item.get("extra") or []:
        if tag == "genreid":
            try:
                value = int(str(text).strip(), 0)
            except ValueError:
                break
            return value or None
    text = item.get("genre")
    if not text:
        return None
    texts = _genre_texts()
    whole = texts.get(_fold(str(text)))
    if whole:
        return whole
    found = [texts[_fold(part)] for part in re.split(r"[/,;|]| - ", str(text)) if _fold(part) in texts]
    if not found:
        return None
    return max(found, key=lambda number: (number & 0xFF != 0, number))  # a sub genre before a main genre


def genre_matches(number: int | None, chosen) -> bool:
    """Whether a game's genre is one of the chosen: a chosen main genre takes all of its sub genres."""
    if number is None:
        return False
    return number in chosen or (number & 0xFF00) in chosen


# The selection --------------------------------------------------------------------------------------------

@dataclass
class Choice:
    """One game of the golden copy and whether the profile takes it (reason None) or why not."""

    folder: str  # the folder of the golden copy
    rom: str  # the game's path in that folder (its gamelist entry)
    files: list  # its files there, relative to the folder (a .cue with its .bin, a game folder's files)
    media: list  # its media there, relative to the folder
    size: int
    rating: float | None
    genre: int | None
    # None: taken; left out: locked, platform, year, genre, metadata, rating, checked, hand, double or size
    reason: str | None = None
    parent_of: str | None = None  # an arcade parent set taken only because this clone of it is (Merkliste 43)
    rule: str | None = None  # what the profile's rules alone say, without the choices by hand
    by_hand: bool | None = None  # brought in (True) or left out (False) by hand, for this profile (Merkliste 153)
    game_size: int = 0  # its files without its media


@dataclass
class Selection:
    profile: Profile
    choices: list  # [Choice]
    extra: dict  # folder -> its files that belong to no game (BIOS, helper files, .bin of a .cue not read)
    orphans: list = field(default_factory=list)  # [(folder, clone)]: taken arcade clones whose parent set is missing
    # With the condition "only verified games" (P1): platforms with taken games and no list, and the taken games not
    # checked yet, as (folder, rom) -> their files in the collection, as (folder, file)
    no_list: list = field(default_factory=list)
    not_checked: dict = field(default_factory=dict)

    def taken(self) -> list:
        return [choice for choice in self.choices if choice.reason is None]

    def parents(self) -> list:
        """The parent sets taken only for a clone of theirs."""
        return [choice for choice in self.taken() if choice.parent_of]

    def hand_counts(self) -> tuple[int, int]:
        """(games brought in, games left out) by hand."""
        chosen = [choice.by_hand for choice in self.choices if choice.by_hand is not None]
        return sum(chosen), len(chosen) - sum(chosen)

    def files(self) -> dict[str, set]:
        """folder -> the relative paths the profile takes there: its games' files and, for a folder with at
        least one game taken, the files that belong to no game. A folder no entry names a game of (DOS: game
        folders alone) goes along as a whole, see whole."""
        chosen: dict[str, set] = {}
        for choice in self.taken():
            chosen.setdefault(choice.folder, set()).update(choice.files)
        for folder in {*chosen, *self.whole}:
            chosen.setdefault(folder, set())
            chosen[folder].update(self.extra.get(folder, ()))
        return chosen

    def size(self) -> int:
        total = sum(choice.size for choice in self.taken())
        folders = {choice.folder for choice in self.taken()} | self.whole
        return total + sum(self._extra_size.get(folder, 0) for folder in folders)

    _extra_size: dict = field(default_factory=dict)
    whole: set = field(default_factory=set)  # folders without a single entry that go along: no rule asks for one


INDEX_FILE_LIMIT = 1024 * 1024  # a real .cue, .gdi or .m3u has a few hundred bytes (Merkliste 95)


def read_index_file(path: Path) -> bytes | None:
    """The content of a .cue, .gdi or .m3u, None if it cannot be read or is no such list: larger than
    INDEX_FILE_LIMIT, or not text (Merkliste 95: a 770 MB "Daytona USA (USA).gdi", a disc image under the wrong
    extension, was read whole over the NAS at each choice of a profile)."""
    try:
        with open(path, "rb") as stream:
            data = stream.read(INDEX_FILE_LIMIT + 1)
    except OSError:
        return None
    if len(data) > INDEX_FILE_LIMIT or b"\x00" in data:
        return None
    return data


def _named_by(folder: Path, rom: str) -> list[str]:
    """The names in a .cue, .gdi or .m3u, as they are written there."""
    path = folder / rom
    suffix = path.suffix.casefold()
    if suffix not in (".cue", ".gdi", ".m3u"):
        return []
    data = read_index_file(path)
    if data is None:
        return []
    text = data.decode("utf-8", errors="replace")
    names = []
    for line in text.splitlines():
        line = line.strip()
        if suffix == ".cue":
            match = re.match(r'FILE\s+"([^"]+)"', line, re.IGNORECASE) or re.match(r"FILE\s+(\S+)", line, re.IGNORECASE)
            if match:
                names.append(match.group(1))
        elif suffix == ".gdi":
            parts = re.findall(r'"[^"]+"|\S+', line)
            if len(parts) >= 5:
                names.append(parts[4].strip('"'))
        elif line and not line.startswith("#"):
            names.append(line)
    return names


def _beside(rom: str, name: str) -> str:
    return str(PurePosixPath(rom).parent / PurePosixPath(name.replace("\\", "/")))


_TRACK = re.compile(r"\(?\btrack\s*0*(\d+)\)?", re.IGNORECASE)


def cue_corrections(folder: Path, rom: str, known: dict[str, str], names=None) -> dict[str, str]:
    """{the name in the .cue rom: the file that is meant} for the files it names that are not there
    (Merkliste 185): "DRACULA UNLEASHED CD1.BIN" in "Dracula Unleashed (USA) (Disc 1).cue" is the .bin of the
    .cue's own name beside it, with several tracks the one of that track. Only where it is certain: no file
    stands for two names, or for one the .cue names rightly. known: casefolded -> the files of the folder."""
    names = _named_by(folder, rom) if names is None else names
    missing = [name for name in names if _beside(rom, name).casefold() not in known]
    if not missing:
        return {}
    cue = PurePosixPath(rom)
    tracks = {}  # (extension, track) -> the files named like the .cue
    for key, file in known.items():
        path = PurePosixPath(key)
        stem = cue.stem.casefold()
        if str(path.parent) != str(cue.parent).casefold() or not path.stem.startswith(stem):
            continue
        rest = path.stem[len(stem):].strip()
        track = _TRACK.fullmatch(rest)
        if not rest or track:
            tracks.setdefault((path.suffix, int(track.group(1)) if track else None), []).append(file)
    found = {}
    for name in missing:
        path = PurePosixPath(name.replace("\\", "/"))
        track = _TRACK.search(path.stem)
        meant = tracks.get((path.suffix.casefold(), int(track.group(1)) if track else None), [])
        if len(meant) != 1:
            return {}
        found[name] = meant[0]
    right = {_beside(rom, name).casefold() for name in names if name not in found}
    taken = [file.casefold() for file in found.values()]
    return {} if len(set(taken)) < len(taken) or right & set(taken) else found


def _referenced(folder: Path, rom: str, known: dict[str, str] | None = None) -> list[str]:
    """The files a .cue, .gdi or .m3u names, relative to the folder. known (casefolded -> file): a name in a
    .cue that is not there gives the file that is meant."""
    if PurePosixPath(rom).suffix.casefold() not in (".cue", ".gdi", ".m3u"):
        return []
    names = _named_by(folder, rom)
    meant = cue_corrections(folder, rom, known, names) if known and rom.casefold().endswith(".cue") else {}
    return [meant.get(name) or _beside(rom, name) for name in names]


def belonging(folder: Path, rom: str, known: dict[str, str] | None = None) -> list[str]:
    """Every file of a game of several files, without rom itself: what it names, and what those name in turn (an
    .m3u its .cue files, each .cue its tracks), relative to the folder (Merkliste 179)."""
    found, waiting, seen = [], [rom], {rom.casefold()}
    while waiting:
        for name in _referenced(folder, waiting.pop(0), known):
            if name.casefold() not in seen:
                seen.add(name.casefold())
                found.append(name)
                waiting.append(name)
    return found


def games_parts(folder: Path, files) -> dict[str, list[str]]:
    """The games of several files among files (relative to the folder): the .m3u, without one the .cue or .gdi ->
    the files it names, as files spells them. A list another one names is no game of its own."""
    from concurrent.futures import ThreadPoolExecutor

    known = {file.casefold(): file for file in files}
    lists = [file for file in files if PurePosixPath(file).suffix.casefold() in (".m3u", ".cue", ".gdi")]
    if not lists:
        return {}
    with ThreadPoolExecutor(max_workers=16) as pool:  # a network drive answers side by side (Merkliste 52)
        named = dict(zip(lists, pool.map(lambda file: belonging(folder, file, known), lists)))
    parts = {file: [known[name.casefold()] for name in names if name.casefold() in known]
             for file, names in named.items()}
    order = {".m3u": 0}
    taken: set[str] = set()
    result = {}
    for file in sorted(lists, key=lambda file: (order.get(PurePosixPath(file).suffix.casefold(), 1), file.casefold())):
        if file in taken:
            continue
        own = [name for name in parts[file] if name not in taken and name not in result]
        if own:
            result[file] = own
            taken.update(own)
    return result


# Clones and their parents --------------------------------------------------------------------------------------

_DAT_SUFFIXES = (".dat", ".xml")
_XML_GAME = re.compile(r"<(?:game|machine)\s([^>]*)>")
_XML_ATTRIBUTE = re.compile(r'(\w+)\s*=\s*"([^"]*)"')
_TEXT_GAME = re.compile(r"^(?:game|machine)\s*\(", re.MULTILINE)
_TEXT_FIELD = re.compile(r'^\s*(name|cloneof)\s+"?([^"\s)]+)"?', re.MULTILINE)
_dat_cache: dict = {}  # path -> ((size, mtime), {clone: parent})


def _read_dat(path: Path) -> dict[str, str]:
    """clone -> parent (both in lower case) of one DAT file: Logiqx XML (game or machine with cloneof) or
    clrmamepro's text format (game ( name ... cloneof ... ))."""
    try:
        stat = path.stat()
        stamp = (stat.st_size, stat.st_mtime_ns)
        if path in _dat_cache and _dat_cache[path][0] == stamp:
            return _dat_cache[path][1]
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {}
    found: dict[str, str] = {}
    if "<" in text[:1000]:
        for match in _XML_GAME.finditer(text):
            attributes = dict(_XML_ATTRIBUTE.findall(match.group(1)))
            if attributes.get("name") and attributes.get("cloneof"):
                found[attributes["name"].casefold()] = attributes["cloneof"].casefold()
    else:
        starts = [match.start() for match in _TEXT_GAME.finditer(text)] + [len(text)]
        for start, end in zip(starts, starts[1:]):
            fields: dict[str, str] = {}
            for key, value in _TEXT_FIELD.findall(text[start:end]):
                fields.setdefault(key, value)
            if fields.get("name") and fields.get("cloneof"):
                found[fields["name"].casefold()] = fields["cloneof"].casefold()
    _dat_cache[path] = (stamp, found)
    return found


def clone_parents(golden: Path, folders) -> dict[str, list[str]]:
    """clone -> its possible parents (lower case, without .zip), from the DAT files (clrmamepro, Logiqx) in the
    arcade folders of the golden copy (mame/clrmamepro/mame2003/mame2003.dat). Versions of MAME may name
    another parent: every one the DATs know, the caller takes the one that is there."""
    from workbench_enrich import is_arcade_folder
    from workbench_golden import MEDIA_FOLDER

    parents: dict[str, list[str]] = {}
    for name in sorted(folders, key=str.casefold):
        if not is_arcade_folder(name):
            continue
        dats = []
        for folder, subfolders, files in os.walk(Path(golden) / name):
            subfolders[:] = [sub for sub in subfolders if sub != MEDIA_FOLDER and not sub.startswith(".")]
            dats += [Path(folder) / file for file in files if os.path.splitext(file)[1].casefold() in _DAT_SUFFIXES
                     and file.casefold() != "gamelist.xml"]
        for path in sorted(dats):
            for clone, parent in _read_dat(path).items():
                known = parents.setdefault(clone, [])
                if parent not in known:
                    known.append(parent)
    return parents


def _take_parents(golden: Path, choices: list) -> list[tuple[str, str]]:
    """An arcade clone needs its parent set in the same folder (split sets): a taken clone takes its parent
    along, whatever the profile asks and beyond its size (like a BIOS); a parent locked by hand stays out.
    Returns the taken clones whose parent is not in the folder at all."""
    from workbench_enrich import is_arcade_folder

    folders = {choice.folder for choice in choices if is_arcade_folder(choice.folder)}
    if not folders or not any(choice.reason is None for choice in choices if choice.folder in folders):
        return []
    parents = clone_parents(golden, folders)
    if not parents:
        return []
    sets: dict[tuple[str, str], Choice] = {}
    for choice in choices:
        path = PurePosixPath(choice.rom)
        if choice.folder in folders and path.suffix.casefold() in (".zip", ".7z") and len(path.parts) == 1:
            sets[(choice.folder, path.stem.casefold())] = choice
    orphans = []
    for choice in choices:
        if choice.reason is not None or choice.folder not in folders:
            continue
        stem = PurePosixPath(choice.rom).stem.casefold()
        candidates = parents.get(stem)
        if not candidates:
            continue
        parent = next((sets[(choice.folder, name)] for name in candidates if (choice.folder, name) in sets), None)
        if parent is None:
            orphans.append((choice.folder, choice.rom))
        elif parent.reason not in (None, "locked", "hand"):
            parent.reason = None
            parent.parent_of = choice.rom
    return orphans


def _standard_folder(name: str) -> str | None:
    """The golden folder of a platform folder's system (arcade: mame), None if the system is not known."""
    from workbench_platforms import BATOCERA, system_of, target_name

    system = system_of(name)
    return None if system is None else target_name(system, BATOCERA)


def select(root: Path, profile: Profile, only_taken: bool = False, progress=None,
           infos: dict | None = None) -> Selection:
    """What the profile takes from the golden copy of the roms folder root (see the module's text).
    only_taken (the export): the folders of platforms the profile does not take are not read at all
    (Merkliste 76); the profile page reads them all, for its numbers per reason. progress(text, done, total)
    counts the platform folders read (Merkliste 88). infos: takes the gamelist entries read, per platform
    folder, so that the export does not read them again (Merkliste 119)."""
    from translations import tr
    from workbench_composed import SIZE as COMPOSED_SIZE, can_compose
    from workbench_db import Collection, has_metadata
    from workbench_export import _golden_info, composes, emulator_file, exported_media, foreign_subfolders
    from workbench_gamelist import is_bios
    from workbench_golden import GAMELIST, MEDIA_FOLDER, golden_folder
    from workbench_platforms import release_year
    from workbench_ports import ports_folder

    drawn = composes(profile) and can_compose()
    golden = golden_folder(Path(root))
    with Collection(root) as collection:
        files = collection.golden_files()
        locked = collection.locked_games()
        if profile.checked:
            from workbench_dat import golden_results

            results = golden_results(collection, files)
        else:
            results = None
    sizes: dict[str, dict[str, int]] = {}
    for path, (_folder, source, size, _mtime) in files.items():
        name, _, relative = path.partition("/")
        if source != GAMELIST:
            sizes.setdefault(name, {})[relative] = size or 0
    platforms = {name.casefold() for name in profile.platforms}
    # a folder that went into another of its system (arcade into mame, Merkliste 44) is chosen with that one
    platforms |= {standard.casefold() for name in profile.platforms
                  if (standard := _standard_folder(name)) is not None}
    by_hand = profile.by_hand or {}
    wanted_folders = platforms | {path.split("/", 1)[0].casefold() for path, take in by_hand.items() if take}
    chosen_genres = set(profile.genres)
    titles: dict[tuple[str, str], str] = {}
    choices, extra, extra_size = [], {}, {}
    names = [name for name in sorted(sizes, key=str.casefold)
             if not (only_taken and platforms and name.casefold() not in wanted_folders)]
    for number, name in enumerate(names, 1):
        if progress:
            progress(tr("profile.counting", platform=name, done=number, total=len(names)), number, len(names))
        own = sizes[name]
        claimed: set[str] = set()
        entries = _golden_info(golden / name) if golden is not None else []
        if infos is not None:
            infos[name] = entries
        year = release_year(name)
        # The .bin of a .cue and the discs of an .m3u go with the game. A golden copy built before 0.50.1 has
        # entries of their own for them.
        files_of = {rom: belonging(golden / name, rom)
                    for rom in (item["rom"].removeprefix("./") for item in entries if item["kind"] == "game")}
        named = {relative for files in files_of.values() for relative in files}
        for item in entries:
            if item["kind"] not in ("game", "folder"):
                continue
            rom = item["rom"].removeprefix("./")
            if rom in named:
                continue
            if item["kind"] == "game" and is_bios(PurePosixPath(rom).name):
                continue  # a BIOS goes with every game of its folder, whatever the profile asks (Merkliste 43)
            if item["kind"] == "folder" or rom not in own:
                game_files = [relative for relative in own if relative.startswith(rom.rstrip("/") + "/")]
            else:
                game_files = [rom] + [relative for relative in files_of[rom] if relative in own]
            if not game_files:
                continue
            by_category = {category: [path.removeprefix("./") for path in paths if path.removeprefix("./") in own]
                           for category, paths in (item.get("media") or {}).items()}
            media = [path for paths in by_category.values() for path in paths]
            # what the target gets (Merkliste 81, 164)
            exported = set(exported_media(profile.backend, transferred({"media": by_category}, profile.leave_out)["media"],
                                          drawn))
            claimed.update(game_files)
            claimed.update(media)
            rating = item.get("rating")
            try:
                rating = float(rating) if rating not in (None, "") else None
            except ValueError:
                rating = None
            choice = Choice(name, rom, game_files, sorted(set(media)),
                            sum(own[relative] for relative in game_files) + (
                                COMPOSED_SIZE * len(exported) if drawn else sum(own[path] for path in exported)),
                            rating or None, genre_number(item))
            choice.game_size = sum(own[relative] for relative in game_files)
            titles[name, rom] = item.get("name") or ""
            if f"{name}/{rom}" in locked:
                choice.reason = "locked"
            elif platforms and name.casefold() not in platforms:
                choice.reason = "platform"
            elif (profile.year_from or profile.year_to) and (
                    year is None or (profile.year_from and year < profile.year_from)
                    or (profile.year_to and year > profile.year_to)):
                choice.reason = "year"
            elif chosen_genres and not genre_matches(choice.genre, chosen_genres):
                choice.reason = "genre"
            elif profile.metadata and not all(has_metadata(wanted, item, (item.get("media") or {}).keys())
                                              for wanted in profile.metadata):
                choice.reason = "metadata"
            elif profile.min_stars and (choice.rating or 0) * 5 < profile.min_stars - 1e-6:
                choice.reason = "rating"
            elif results is not None and results.is_out(f"{name}/{relative}" for relative in game_files):
                choice.reason = "checked"
            choice.rule = choice.reason
            if choice.reason != "locked" and f"{name}/{rom}" in by_hand:
                choice.by_hand = by_hand[f"{name}/{rom}"]
                choice.reason = None if choice.by_hand else "hand"
            choices.append(choice)
        # Files no entry names go along as helper files (a BIOS) or game folders (DOS), but a collection of games in
        # a subfolder (nes/HACKS) never does: the target has no such folder (Merkliste 86, 87).
        foreign = foreign_subfolders(golden / name) if golden is not None else set()
        ports = golden is not None and ports_folder(golden / name)  # the settings of a port are its data
        rest = [relative for relative in own if relative not in claimed
                and not relative.startswith(f"{MEDIA_FOLDER}/") and relative.split("/", 1)[0] not in foreign
                and (ports and "/" in relative or not emulator_file(relative))]
        extra[name] = rest
        extra_size[name] = sum(own[relative] for relative in rest)
    selection = Selection(profile, choices, extra, extra_size)
    if not (chosen_genres or profile.metadata or profile.min_stars or profile.max_bytes):
        known = {choice.folder for choice in choices}
        selection.whole = {
            name for name in names if extra[name] and name not in known
            and (not platforms or name.casefold() in platforms)
            and (not (profile.year_from or profile.year_to) or (year := release_year(name)) is not None
                 and (not profile.year_from or year >= profile.year_from)
                 and (not profile.year_to or year <= profile.year_to))}
    if profile.doubles:
        _one_version(choices, titles, profile.doubles)
    if profile.max_bytes:
        _fill_limit(choices, extra_size, profile.max_bytes)
    if golden is not None:
        selection.orphans = _take_parents(golden, choices)
    if results is not None:
        taken = selection.taken()
        selection.no_list = sorted(({choice.folder for choice in taken} | selection.whole) - results.listed,
                                   key=str.casefold)
        for choice in taken:
            if waiting := results.waiting(f"{choice.folder}/{relative}" for relative in choice.files):
                selection.not_checked[choice.folder, choice.rom] = waiting
    return selection


_VMU_SAVE = re.compile(r"\.[A-D][12]\.bin$", re.IGNORECASE)  # Redream's save games: Crazy Taxi.A1.bin


def _one_version(choices: list, titles: dict, size: str) -> None:
    """Of a game a folder of the golden copy holds several times (Power Stone 2 as .cdi and as .chd: the rules rank
    them alike) only the larger or the smaller version is taken, the others are left out ("double", Merkliste 155).
    One game: the same file name without brackets, or the same whole name in the gamelist.xml with the same numbers in the
    file names, as the rules compare names. The discs of a version count together, and a version whose discs the
    chosen one does not have stays. Not in arcade folders (a clone is a game of its own there), ports and folders
    of no known system. A version brought in by hand stays and is the one taken."""
    from itertools import count

    from rom_cleanup_workbench import _INDEX_SUFFIXES, game_key, parse_filename, sequel_numbers
    from workbench_enrich import is_arcade_folder
    from workbench_platforms import system_of

    part = re.compile(r"^(?:disc|disk|cd|side|seite|part|teil|track)\s*\w+(?:\s*of\s*\w+)?$", re.IGNORECASE)
    by_key: dict[tuple, int] = {}  # (folder, what names the game) -> its group
    groups: dict[int, list] = {}
    numbers = count()
    plain: dict[str, bool] = {}
    for choice in choices:
        if choice.reason is not None:
            continue
        folder, name = choice.folder, PurePosixPath(choice.rom).name
        if folder not in plain:
            plain[folder] = system_of(folder) not in (None, "ports") and not is_arcade_folder(folder)
        if not plain[folder] or _VMU_SAVE.search(name):
            continue
        if PurePosixPath(name).suffix.casefold() in _INDEX_SUFFIXES and len(choice.files) == 1:
            continue  # a .cue whose .bin is an entry of its own: no second version of it
        game, tags = parse_filename(name)
        parts = frozenset(" ".join(tag.casefold().split()) for tag in tags if part.match(tag.strip())) or {""}
        version = (PurePosixPath(name).suffix.casefold(), game,
                   tuple(tag for tag in tags if not part.match(tag.strip())))
        keys = [(folder, "file", game_key(game))]
        title = titles.get((folder, choice.rom))
        if title:
            keys.append((folder, "title", game_key(title), sequel_numbers(game)))
        known = sorted({by_key[key] for key in keys if key in by_key})
        group = known[0] if known else next(numbers)
        members = groups.setdefault(group, [])
        for other in known[1:]:  # its names join two groups into one game
            members += groups.pop(other)
            for key, number in by_key.items():
                if number == other:
                    by_key[key] = group
        for key in keys:
            by_key[key] = group
        members.append((choice, version, parts))
    for members in groups.values():
        versions: dict[tuple, list] = {}
        for choice, version, parts in members:
            versions.setdefault(version, []).append((choice, parts))
        if len(versions) < 2:
            continue

        def rank(version) -> tuple:
            own = versions[version]
            total = sum(choice.game_size for choice, _parts in own)
            return (not any(choice.by_hand for choice, _parts in own), -len({p for _c, parts in own for p in parts}),
                    -total if size == "larger" else total, str(version))

        best = min(versions, key=rank)
        has = {name for _choice, parts in versions[best] for name in parts}
        for version, own in versions.items():
            if version == best or not {name for _choice, parts in own for name in parts} <= has:
                continue
            for choice, _parts in own:
                if not choice.by_hand:
                    choice.reason = "double"


def _fill_limit(choices: list, extra_size: dict, limit: int) -> None:
    """Fills the size limit platform by platform (Merkliste 79): each folder in turn gives its next best game
    (by rating, then name), until no folder has one left; a game that no longer fits is left out ("size") and
    its folder goes on with its next one. A folder's files that belong to no game count once, with its first
    game."""
    queues: dict[str, list] = {}
    brought = [choice for choice in choices if choice.reason is None and choice.by_hand]
    for choice in sorted((choice for choice in choices if choice.reason is None and not choice.by_hand),
                         key=lambda choice: (-(choice.rating or 0), choice.rating is None, choice.rom.casefold())):
        queues.setdefault(choice.folder, []).append(choice)
    # Games brought in by hand come first and stay, whatever the size: the user chose each of them (Merkliste 153).
    opened = {choice.folder for choice in brought}
    used = sum(choice.size for choice in brought) + sum(extra_size.get(folder, 0) for folder in opened)
    order = sorted(queues, key=str.casefold)
    while order:
        for folder in list(order):
            choice = queues[folder].pop(0)
            if not queues[folder]:
                order.remove(folder)
            cost = choice.size + (extra_size.get(folder, 0) if folder not in opened else 0)
            if used + cost > limit:
                choice.reason = "size"
                continue
            used += cost
            opened.add(folder)


def locked_files(root: Path) -> dict[str, set]:
    """folder of the golden copy -> the files of its games locked by hand (a .cue with its .bin), for the export
    of the whole golden copy: they stay out, and a copy an earlier export put there goes."""
    from workbench_db import Collection

    with Collection(root) as collection:
        if not collection.locked_games():
            return {}
    found: dict[str, set] = {}
    for choice in select(root, Profile("", "")).choices:
        if choice.reason == "locked":
            found.setdefault(choice.folder, set()).update(choice.files)
    return found
